"""Multi-agent cc-switch control plane. Bind to loopback behind authenticated Nginx."""
import functools
import hashlib
import json
import os
import re
import select
import sqlite3
import stat
import subprocess
import threading
import uuid
import tomllib
import time

import models_json_manager as models_file
from pathlib import Path
from contextlib import contextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from runtime_info import load_runtime
from panel_settings import Settings, normalize_origin
from model_catalog import catalog_scope, read_catalog, write_catalog
from codex_diagnostics import inspect_codex_config
import codex_connection_validation as connection_validation

ROOT = Path(__file__).parent
RUNTIME_INFO = load_runtime(ROOT)
SETTINGS = Settings.from_env()
CC = SETTINGS.cc
MODELS_JSON = SETTINGS.codex_models_json
MODEL_OWNERSHIP = SETTINGS.codex_model_ownership
DB = SETTINGS.db
BACKUPS = SETTINGS.backups
CODEX_CONFIG = SETTINGS.codex_config
PUBLIC_ORIGINS = SETTINGS.public_origins
APPS = {'claude': 'Claude Code', 'codex': 'Codex', 'gemini': 'Gemini',
        'open-code': 'OpenCode', 'hermes': 'Hermes', 'open-claw': 'OpenClaw', 'pi': 'Pi'}
DB_APPS = {'open-code': 'opencode', 'open-claw': 'openclaw'}
GROUPS = ['auth', 'provider', 'mcp', 'prompts', 'skills', 'config', 'proxy',
          'settings', 'failover', 'sessions', 'hermes', 'daemon', 'env', 'deeplink']
MASK = '••••••••'
SECRET = re.compile(r'(key|token|secret|password|credential|authorization)', re.I)
LOCK = threading.RLock()
JOBS = {}
JOB_LOCK = threading.Lock()
CONNECTION_RECEIPTS = connection_validation.ValidationReceipts()
CONNECTION_RECEIPTS_LOCK = threading.Lock()
CONNECTION_MODEL_DIRECTORIES = connection_validation.ModelDirectories()
CONNECTION_MODEL_LOCK = threading.Lock()
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.mount('/static', StaticFiles(directory=ROOT / 'static'), name='static')


def agent(value):
    if value not in APPS:
        raise HTTPException(400, '不支持的 Agent')
    return value


def db_agent(value):
    return DB_APPS.get(agent(value), value)


def run_cc(args, selected='codex', timeout=90):
    try:
        p = subprocess.run([CC, '--app', agent(selected), *args], capture_output=True,
                           text=True, timeout=timeout, stdin=subprocess.DEVNULL,
                           env={**os.environ, 'NO_COLOR': '1', 'TERM': 'dumb'})
        output = re.sub(r'\x1b\[[0-9;]*[A-Za-z]', '', (p.stdout or '') + (p.stderr or ''))
        return p.returncode, output.strip()
    except subprocess.TimeoutExpired:
        raise HTTPException(504, '命令执行超时；请刷新状态确认结果后再操作')
    except OSError:
        raise HTTPException(503, '无法启动 cc-switch，请检查服务环境')


def cli(args, selected='codex'):
    with LOCK:
        code, out = run_cc(args, selected)
    if code:
        raise HTTPException(400, out or f'cc-switch 退出码 {code}')
    return {'ok': True, 'output': out, 'message': '操作完成'}


def run_pty(args, selected='codex', timeout=60, answer='y\n'):
    """经伪终端执行 cc-switch:用于必须交互确认的子命令(如 provider delete 会读 /dev/tty)。"""
    import pty as _pty
    argv = [CC, '--app', agent(selected), *args]
    pid, fd = _pty.fork()
    if pid == 0:
        os.environ['TERM'] = 'dumb'
        os.environ['NO_COLOR'] = '1'
        os.execv(argv[0], argv)
    output = ''
    sent = False
    start = time.monotonic()
    status = None
    while time.monotonic() - start < timeout:
        r, _, _ = select.select([fd], [], [], 0.3)
        if r:
            try:
                chunk = os.read(fd, 4096)
            except OSError:
                chunk = b''
            text = chunk.decode('utf-8', 'replace')
            output += text
            if not sent and '?' in text:
                os.write(fd, answer.encode())
                sent = True
        done, exitcode = os.waitpid(pid, os.WNOHANG)
        if done:
            status = os.waitstatus_to_exitcode(exitcode)
            break
    else:
        os.kill(pid, 9)
        os.waitpid(pid, 0)
        raise HTTPException(504, '命令执行超时；请刷新状态确认结果后再操作')
    try:
        os.read(fd, 4096)
    except OSError:
        pass
    os.close(fd)
    output = re.sub(r'\x1b\[[0-9;]*[A-Za-z]', '', output)
    return status if status is not None else 1, output.strip()


@contextmanager
def database(write=False):
    path = Path(DB).expanduser().resolve()
    try:
        if not path.is_file():
            raise FileNotFoundError(path)
        mode = 'rw' if write else 'ro'
        uri = f'{path.as_uri()}?mode={mode}'
        con = sqlite3.connect(uri, uri=True, timeout=15)
    except (OSError, sqlite3.Error, ValueError) as error:
        raise HTTPException(503, '无法打开现有 cc-switch 数据库；请检查 CC_SWITCH_DB 和服务权限') from error
    con.row_factory = sqlite3.Row
    try:
        yield con
        if write:
            con.commit()
    except sqlite3.DatabaseError as error:
        try:
            con.rollback()
        except sqlite3.Error:
            pass
        raise HTTPException(503, '无法读取现有 cc-switch 数据库；请检查数据库文件和服务权限') from error
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


def backup():
    try:
        for directory in (*reversed(BACKUPS.parents), BACKUPS):
            try:
                metadata = directory.lstat()
            except FileNotFoundError:
                directory.mkdir(mode=0o700, exist_ok=True)
                metadata = directory.lstat()
            if stat.S_ISLNK(metadata.st_mode):
                raise HTTPException(503, '数据库备份路径不能包含符号链接')
            if not stat.S_ISDIR(metadata.st_mode):
                raise HTTPException(503, '数据库备份路径必须为目录')
            current_user = getattr(os, 'geteuid', lambda: metadata.st_uid)()
            mode = stat.S_IMODE(metadata.st_mode)
            if directory == BACKUPS:
                if metadata.st_uid != current_user or mode & 0o777 != 0o700:
                    raise HTTPException(503, '数据库备份目录必须由服务账户拥有且仅服务账户可访问')
            elif mode & 0o222:
                trusted_owner = metadata.st_uid in (0, current_user)
                if not trusted_owner or (mode & 0o022 and not mode & stat.S_ISVTX):
                    raise HTTPException(503, '数据库备份目录不能位于不可信的共享可写父目录中')
    except OSError as error:
        raise HTTPException(503, '无法准备安全的数据库备份目录；请检查 CC_SWITCH_BACKUPS') from error
    target = BACKUPS / f'{time.time_ns()}.db'
    with database() as source:
        dest = sqlite3.connect(target)
        try:
            source.backup(dest)
        finally:
            dest.close()
    target.chmod(0o600)
    for old in sorted(BACKUPS.glob('*.db'))[:-30]:
        old.unlink()


def redact(value):
    if isinstance(value, dict):
        return {k: MASK if SECRET.search(k) and v else redact(v) for k, v in value.items()}
    if isinstance(value, list):
        return [redact(v) for v in value]
    return value


def merge_secret(new, old):
    if new == MASK:
        return old
    if isinstance(new, dict):
        return {k: merge_secret(v, old.get(k) if isinstance(old, dict) else None) for k, v in new.items()}
    if isinstance(new, list):
        return [merge_secret(v, old[i] if isinstance(old, list) and i < len(old) else None) for i, v in enumerate(new)]
    return new


def summary(cfg):
    env = cfg.get('env') if isinstance(cfg.get('env'), dict) else {}
    toml = cfg.get('config')
    def pick(pattern):
        m = re.search(pattern, toml or '', re.M) if isinstance(toml, str) else None
        return m.group(1) if m else None
    options = cfg.get('options') if isinstance(cfg.get('options'), dict) else {}
    models = cfg.get('models')
    native_model = cfg.get('model') if isinstance(cfg.get('model'), str) else None
    if not native_model and isinstance(models, list) and models:
        native_model = models[0].get('id') if isinstance(models[0], dict) else str(models[0])
    return {'base_url': cfg.get('baseUrl') or cfg.get('baseURL') or cfg.get('base_url') or options.get('baseURL') or env.get('ANTHROPIC_BASE_URL') or env.get('GOOGLE_GEMINI_BASE_URL') or env.get('GEMINI_BASE_URL') or pick(r'base_url\s*=\s*"([^"]+)"'),
            'model': native_model or env.get('ANTHROPIC_MODEL') or env.get('GEMINI_MODEL') or pick(r'^\s*model\s*=\s*"([^"]+)"')}


@app.exception_handler(HTTPException)
async def http_error(req, exc):
    if isinstance(exc.detail, dict):
        detail = exc.detail
        body = {'ok': False, 'error': str(detail.get('error', '操作未完成'))}
        if detail.get('category') in {'invalid_url', 'invalid_credentials', 'invalid_model', 'unsupported_protocol',
                                      'timeout', 'network_error', 'upstream_error', 'invalid_response', 'response_too_large'}:
            body['category'] = detail['category']
        if isinstance(detail.get('status'), int) and 100 <= detail['status'] <= 599:
            body['status'] = detail['status']
        if isinstance(detail.get('saved'), bool):
            body['saved'] = detail['saved']
        if isinstance(detail.get('applied'), bool):
            body['applied'] = detail['applied']
        if detail.get('stage') in ('apply', 'file_sync'):
            body['stage'] = detail['stage']
            revision = detail.get('revision')
            if isinstance(revision, str) and re.fullmatch(r'[0-9a-f]{64}', revision):
                body['revision'] = revision
    else:
        body = {'ok': False, 'error': str(exc.detail)}
    return JSONResponse(body, status_code=exc.status_code)


@app.middleware('http')
async def headers(request: Request, call_next):
    # Same-origin browser mutations only; upstream Basic Auth remains required.
    if request.method not in ('GET', 'HEAD', 'OPTIONS'):
        origin = request.headers.get('origin')
        if origin:
            try:
                normalized_origin = normalize_origin(origin)
                request_origin = normalize_origin(f'{request.url.scheme}://{request.headers.get("host", "")}')
            except ValueError:
                normalized_origin = request_origin = None
            if normalized_origin not in PUBLIC_ORIGINS and normalized_origin != request_origin:
                return JSONResponse({'ok': False, 'error': '拒绝跨站写入请求'}, status_code=403)
    response = await call_next(request)
    response.headers['Cache-Control'] = 'no-store'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'DENY'
    response.headers['Referrer-Policy'] = 'same-origin'
    return response


@app.get('/', response_class=HTMLResponse)
def index():
    return (ROOT / 'index.html').read_text()


@app.get('/api/state')
def state(app: str = 'codex'):
    agent(app)
    with database() as con:
        counts = {r['app_type']: r['n'] for r in con.execute('SELECT app_type,count(*) n FROM providers GROUP BY app_type')}
        rows = con.execute('SELECT * FROM providers WHERE app_type=? ORDER BY is_current DESC,sort_index,created_at', (db_agent(app),)).fetchall()
    providers = []
    for row in rows:
        cfg = json.loads(row['settings_config'] or '{}')
        providers.append({**{k: row[k] for k in ('id', 'name', 'website_url', 'notes', 'is_current', 'in_failover_queue')}, **summary(cfg)})
    return {'ok': True, 'app': app, 'agents': [{'id': k, 'name': v, 'count': counts.get(DB_APPS.get(k, k), 0)} for k, v in APPS.items()], 'providers': providers, 'live': read_live_codex() if app == 'codex' else None}


@app.get('/api/runtime')
def runtime():
    return RUNTIME_INFO


class Provider(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    base_url: str = ''
    api_key: str = ''
    model: str = ''
    wire_api: str = ''
    config: dict | None = None
    website_url: str = ''
    notes: str = ''


class CodexConnectionDraft(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    base_url: str = ''
    api_key: str = ''
    wire_api: str = 'responses'
    model: str = ''
    models: list[str] = Field(default_factory=list, max_length=500)
    website_url: str = ''
    notes: str = ''
    receipt: str = ''


def checked_connection_fields(p, require_model=True):
    name = p.name.strip()
    if not name or any(ord(c) < 32 or ord(c) == 127 for c in name):
        raise HTTPException(400, '名称无效')
    if any(ord(c) < 32 or ord(c) == 127 for c in p.api_key):
        raise HTTPException(400, '凭据格式无效')
    if p.wire_api not in connection_validation.PROTOCOLS:
        raise HTTPException(400, '不支持此 Codex API 协议')
    try:
        default_base = 'https://api.anthropic.com/v1' if p.wire_api == 'anthropic' else 'https://api.openai.com/v1'
        base = connection_validation.validate_url(p.base_url or default_base)
    except connection_validation.ValidationError:
        raise HTTPException(400, 'API 地址无效；请使用不含查询参数或登录信息的 HTTP(S) 地址') from None
    if require_model and not p.model.strip():
        raise HTTPException(400, '请填写模型 ID')
    return name, base


@app.post('/api/codex/connections/models')
def codex_connection_models(p: CodexConnectionDraft):
    _, base = checked_connection_fields(p, require_model=False)
    try:
        models = connection_validation.fetch_models(base, p.api_key, p.wire_api)
    except connection_validation.ValidationError as exc:
        body = {'error': '无法获取模型目录', 'category': exc.category}
        if exc.status is not None:
            body['status'] = exc.status
        if exc.detail:
            body['error'] += f'（上游 HTTP {exc.status if exc.status is not None else "?"}: {exc.detail}）'
        raise HTTPException(502, body)
    with CONNECTION_MODEL_LOCK:
        CONNECTION_MODEL_DIRECTORIES.put(base, p.api_key, p.wire_api, models)
    return {'ok': True, 'models': models}


@app.post('/api/codex/connections/validate')
def codex_connection_validate(p: CodexConnectionDraft):
    _, base = checked_connection_fields(p)
    try:
        connection_validation.probe_model(base, p.api_key, p.wire_api, p.model)
    except connection_validation.ValidationError as exc:
        body = {'error': '模型请求检测未通过', 'category': exc.category}
        if exc.status is not None:
            body['status'] = exc.status
        if exc.detail:
            body['error'] += f'（上游 HTTP {exc.status if exc.status is not None else "?"}: {exc.detail}）'
        raise HTTPException(502, body)
    with CONNECTION_RECEIPTS_LOCK:
        receipt = CONNECTION_RECEIPTS.issue(base, p.api_key, p.wire_api, p.model)
    return {'ok': True, 'receipt': receipt, 'message': '本次模型请求检测通过'}


@app.post('/api/codex/connections')
def codex_connection_create(p: CodexConnectionDraft):
    name, base = checked_connection_fields(p)
    with CONNECTION_RECEIPTS_LOCK:
        if not CONNECTION_RECEIPTS.valid(p.receipt, base, p.api_key, p.wire_api, p.model):
            raise HTTPException(409, '检测凭据已失效或与当前字段不匹配，请重新检测')
        pid = str(uuid.uuid4())
        auth_key = 'ANTHROPIC_AUTH_TOKEN' if p.wire_api == 'anthropic' else 'OPENAI_API_KEY'
        provider = 'custom'
        toml = (f'model = {json.dumps(p.model.strip())}\n'
                f'model_provider = {json.dumps(provider)}\n\n'
                f'[model_providers.{provider}]\nname = {json.dumps(name)}\n'
                f'base_url = {json.dumps(base)}\nwire_api = {json.dumps(p.wire_api)}\n'
                'requires_openai_auth = true\n')
        cfg = {'auth': {auth_key: p.api_key}, 'config': toml}
        try:
            with LOCK, database(True) as con:
                con.execute('INSERT INTO providers(id,app_type,name,settings_config,website_url,notes,is_current) VALUES(?,?,?,?,?,?,0)',
                            (pid, 'codex', name, json.dumps(cfg, ensure_ascii=False), p.website_url, p.notes))
        except sqlite3.Error:
            raise HTTPException(500, '连接未能保存，请保留表单内容后重试') from None
        CONNECTION_RECEIPTS.consume_validated(p.receipt)
    catalog_saved = False
    with CONNECTION_MODEL_LOCK:
        models = CONNECTION_MODEL_DIRECTORIES.get(base, p.api_key, p.wire_api)
    if p.model.strip() not in models:
        models.insert(0, p.model.strip())
    try:
        with database(True) as con:
            write_catalog(con, pid, cfg, models, int(time.time()))
        catalog_saved = True
    except (sqlite3.Error, ValueError, TypeError):
        pass
    return {'ok': True, 'created': True, 'id': pid, 'catalog_saved': catalog_saved,
            'message': '已添加，模型请求检测通过' if catalog_saved else '已添加，模型请求检测通过；模型目录未保存'}


def validate_provider(p, selected):
    agent(selected)
    if not p.name.strip():
        raise HTTPException(400, '名称不能为空')
    if p.config is not None and selected == 'codex' and 'config' in p.config:
        try:
            if not isinstance(p.config['config'], str):
                raise ValueError('Codex config 必须为 TOML 文本')
            tomllib.loads(p.config['config'])
        except (ValueError, tomllib.TOMLDecodeError) as exc:
            raise HTTPException(400, 'Codex TOML 无效：' + str(exc))


@app.get('/api/providers/{pid}')
def get_provider(pid: str, app: str = 'codex'):
    agent(app)
    with database() as con:
        row = con.execute('SELECT * FROM providers WHERE app_type=? AND id=?', (db_agent(app), pid)).fetchone()
    if not row:
        raise HTTPException(404, '供应商不存在')
    return {'ok': True, 'name': row['name'], 'config': redact(json.loads(row['settings_config'])), 'notes': row['notes'], 'website_url': row['website_url']}


@app.post('/api/providers')
def add_provider(p: Provider, app: str = 'codex'):
    validate_provider(p, app)
    args = ['provider', 'add', '--name', p.name.strip()]
    if p.config is not None:
        args += ['--config', json.dumps(p.config)]
    else:
        for flag, val in [('base-url', p.base_url), ('api-key', p.api_key), ('model', p.model), ('api-format', p.wire_api)]:
            if val.strip():
                args += [f'--{flag}', val.strip()]
    for flag, val in [('website-url', p.website_url), ('notes', p.notes)]:
        if val:
            args += [f'--{flag}', val]
    return cli(args, app)


@app.put('/api/providers/{pid}')
def edit_provider(pid: str, p: Provider, app: str = 'codex'):
    validate_provider(p, app)
    if p.config is None:
        raise HTTPException(400, '编辑需要完整 JSON 配置')
    with LOCK:
        backup()
        with database(True) as con:
            row = con.execute('SELECT settings_config,is_current FROM providers WHERE app_type=? AND id=?', (db_agent(app), pid)).fetchone()
            if not row:
                raise HTTPException(404, '供应商不存在')
            cfg = merge_secret(p.config, json.loads(row['settings_config']))
            con.execute('UPDATE providers SET name=?,settings_config=?,notes=?,website_url=? WHERE app_type=? AND id=?',
                        (p.name.strip(), json.dumps(cfg, ensure_ascii=False), p.notes, p.website_url, db_agent(app), pid))
        if row['is_current']:
            code, out = run_cc(['use', pid], app)
            if code:
                raise HTTPException(409, '数据库已保存，但生效配置刷新失败：' + out)
            if app == 'codex':
                verify_codex_sync(cfg, '配置已保存，但服务器文件配置尚未同步')
    return {'ok': True, 'message': '配置已保存', 'output': ''}


@app.post('/api/codex/providers/{pid}/push-models')
def push_models_to_codex_file(pid: str, app: str = 'codex'):
    """把该连接“同步模型”得到的目录并入 codex /model 选择列表(models.json)。"""
    if app != 'codex':
        raise HTTPException(400, '仅 Codex 连接可并入 /model')
    with LOCK:
        with database() as con:
            row = con.execute("SELECT settings_config FROM providers WHERE app_type='codex' AND id=?", (pid,)).fetchone()
            if not row:
                raise HTTPException(404, 'Codex 连接不存在')
            cat = read_catalog(con, pid, json.loads(row['settings_config']))
        if not cat or not cat['models']:
            raise HTTPException(400, '该连接还没有已同步的模型目录；请先在模型工作台点“同步模型”')
        try:
            result = models_file.merge_provider(MODELS_JSON, MODEL_OWNERSHIP, pid, cat['models'])
        except (OSError, ValueError) as error:
            raise HTTPException(503, '无法更新 /model 目录，请检查模型文件及归属文件的格式和权限') from error
    return {'ok': True, 'message': f"已并入 /model：新增 {len(result['added'])} 个，目录共 {result['total']} 个",
            'added': result['added'], 'total': result['total']}


@app.delete('/api/providers/{pid}')
def delete_provider(pid: str, app: str = 'codex'):
    # provider delete 会弹交互确认(读 /dev/tty),无 TTY 环境必须走 pty 自动应答
    with LOCK:
        lookup = 'SELECT 1 FROM providers WHERE app_type=? AND id=?'
        key = (db_agent(app), pid)
        with database() as con:
            exists = con.execute(lookup, key).fetchone()
        output = ''
        if exists:
            code, output = run_pty(['provider', 'delete', pid], app, timeout=60)
            if code:
                raise HTTPException(400, output or f'cc-switch 退出码 {code}')
            with database() as con:
                if con.execute(lookup, key).fetchone():
                    raise HTTPException(409, '连接仍存在，删除未完成')
        if app == 'codex':
            try:
                models_file.remove_provider(MODELS_JSON, MODEL_OWNERSHIP, pid)
            except (OSError, ValueError):
                return {'ok': True, 'output': output,
                        'message': '连接已删除，/model 目录清理未完成。请检查模型文件及归属文件的格式和权限。'}
    return {'ok': True, 'output': output, 'message': '连接已删除'}


@app.post('/api/providers/{pid}/{action}')
def provider_action(pid: str, action: str, app: str = 'codex', revision: str | None = None):
    commands = {'switch': 'switch', 'test': 'speedtest', 'models': 'fetch-models', 'check': 'stream-check', 'duplicate': 'duplicate', 'quota': 'quota'}
    if action not in commands:
        raise HTTPException(400, '不支持的操作')
    if revision is not None and (app != 'codex' or action != 'switch'):
        raise HTTPException(400, '版本校验仅适用于 Codex 连接应用')
    if app == 'codex' and action == 'switch':
        with LOCK:
            with database() as con:
                row = codex_provider_row(con, pid)
            if revision is not None:
                require_codex_revision(row, revision)
                live = apply_saved_codex(pid, json.loads(row['settings_config']), revision)
                return {'ok': True, 'saved': True, 'applied': True, 'stage': 'verified', 'revision': revision,
                        'live': live, 'message': '连接已启用并核对服务器配置文件'}
            result = cli(['provider', 'switch', pid], app)
            result['live'] = verify_codex_sync(json.loads(row['settings_config']), '切换命令已执行，但服务器文件配置尚未同步')
            result['message'] = '连接已启用并核对服务器配置文件'
            return result
    return cli(['provider', commands[action], pid], app)


@app.get('/api/resources/{kind}')
def resources(kind: str, app: str = 'codex'):
    agent(app)
    if kind not in ('mcp', 'prompts', 'skills'):
        raise HTTPException(400, '不支持的资源')
    table = {'mcp': 'mcp_servers', 'prompts': 'prompts', 'skills': 'skills'}[kind]
    with database() as con:
        rows = con.execute(f'SELECT * FROM {table}' + (' WHERE app_type=?' if kind == 'prompts' else ''), (db_agent(app),) if kind == 'prompts' else ()).fetchall()
    return {'ok': True, 'items': [redact(dict(r)) if kind != 'mcp' else {**dict(r), 'server_config': redact(json.loads(r['server_config']))} for r in rows]}


class Resource(BaseModel):
    id: str = Field(min_length=1, max_length=160, pattern=r'^[a-zA-Z0-9_.:/-]+$')
    name: str = Field(min_length=1, max_length=150)
    content: str = ''
    description: str = ''
    config: dict = Field(default_factory=dict)
    apps: list[str] = Field(default_factory=list)


@app.put('/api/resources/{kind}')
def save_resource(kind: str, p: Resource, app: str = 'codex'):
    agent(app)
    if kind not in ('mcp', 'prompts'):
        raise HTTPException(400, '此资源请通过功能工作台管理')
    if not p.name.strip():
        raise HTTPException(400, '名称不能为空')
    if kind == 'mcp' and not (p.config.get('command') or p.config.get('url')):
        raise HTTPException(400, 'MCP 配置需要 command 或 url')
    for a in p.apps:
        agent(a)
    with LOCK:
        backup()
        with database(True) as con:
            if kind == 'mcp':
                row = con.execute('SELECT * FROM mcp_servers WHERE id=?', (p.id,)).fetchone()
                cfg = merge_secret(p.config, json.loads(row['server_config']) if row else {})
                con.execute('INSERT INTO mcp_servers(id,name,server_config,description) VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET name=excluded.name,server_config=excluded.server_config,description=excluded.description', (p.id, p.name, json.dumps(cfg), p.description))
                columns = {r['name'] for r in con.execute('PRAGMA table_info(mcp_servers)')}
                targets = []
                for a in APPS:
                    col = 'enabled_' + a.replace('-', '')
                    if col in columns:
                        if a in p.apps or (row and row[col]):
                            targets.append(a)
                        con.execute(f'UPDATE mcp_servers SET {col}=? WHERE id=?', (a in p.apps, p.id))
            else:
                con.execute('INSERT INTO prompts(id,app_type,name,content,description,enabled,created_at,updated_at) VALUES(?,?,?,?,?,0,?,?) ON CONFLICT(id,app_type) DO UPDATE SET name=excluded.name,content=excluded.content,description=excluded.description,updated_at=excluded.updated_at', (p.id, db_agent(app), p.name, p.content, p.description, int(time.time()), int(time.time())))
                active = con.execute('SELECT enabled FROM prompts WHERE id=? AND app_type=?', (p.id, db_agent(app))).fetchone()[0]
        if kind == 'mcp':
            failures = []
            for target in targets:
                code, out = run_cc(['mcp', 'sync'], target)
                if code:
                    failures.append(f'{target}: {out}')
            if failures:
                raise HTTPException(409, 'MCP 已保存，但部分 Agent 同步失败：' + '\n'.join(failures))
        if kind == 'prompts' and active:
            return cli(['prompts', 'activate', p.id], app)
    return {'ok': True, 'message': '已保存', 'output': ''}


@functools.lru_cache(maxsize=512)
def command_help(path: tuple):
    if not path or path[0] not in GROUPS or len(path) > 5 or any(not re.fullmatch(r'[a-z][a-z0-9-]*', x) for x in path):
        raise HTTPException(400, '无效命令路径')
    code, out = run_cc([*path, '--help'], timeout=10)
    if code:
        raise HTTPException(400, out)
    commands, fields = [], []
    section = ''
    current = None
    for line in out.splitlines():
        if line in ('Commands:', 'Options:', 'Arguments:'):
            section = line[:-1]
            current = None
            continue
        if section == 'Commands':
            m = re.match(r'^  ([a-z][\w-]*)\s+(.+)', line)
            if m and m[1] != 'help':
                commands.append({'name': m[1], 'description': m[2]})
        elif section == 'Options':
            m = re.match(r'^\s+(?:-[a-zA-Z], )?(--[\w-]+)(?:[ =](<[^>]+>|\[[^\]]+\]))?\s*(.*)', line)
            if m and m[1] not in ('--help', '--verbose', '--app'):
                current = {'name': m[1], 'value': bool(m[2]), 'placeholder': m[2] or '', 'description': m[3], 'required': False}
                fields.append(current)
            elif line.startswith('          ') and current and not line.strip().startswith('['):
                current['description'] = (current['description'] + ' ' + line.strip()).strip()
        elif section == 'Arguments':
            m = re.match(r'^  ([<\[][^>\]]+[>\]])\s*(.*)', line)
            if m:
                current = {'name': m[1], 'value': True, 'positional': True, 'required': m[1].startswith('<'), 'description': m[2]}
                fields.append(current)
            elif line.startswith('          ') and current:
                current['description'] = (current['description'] + ' ' + line.strip()).strip()
    interactive = (path[0] == 'auth' and path[-1] in ('login', 'add')) or (path[0] == 'mcp' and path[-1] in ('add', 'edit')) or (path[0] == 'provider' and path[-1] == 'edit') or (path[0] == 'prompts' and path[-1] in ('create', 'edit')) or path[-1] in ('serve', 'watch', 'follow')
    return {'ok': True, 'path': list(path), 'help': out, 'commands': commands, 'fields': fields, 'interactive': interactive}


@app.get('/api/commands')
def commands(path: str = ''):
    if not path:
        return {'ok': True, 'commands': [{'name': g} for g in GROUPS]}
    return command_help(tuple(path.split('/')))


class Command(BaseModel):
    path: list[str] = Field(min_length=1, max_length=5)
    values: dict[str, str | bool | list[str]] = Field(default_factory=dict)
    confirmed: bool = False


@app.post('/api/commands')
def execute(p: Command, app: str = 'codex'):
    agent(app)
    # Validate every path segment against the installed CLI, never invoke a shell.
    for i in range(1, len(p.path)):
        parent = command_help(tuple(p.path[:i]))
        if p.path[i] not in [c['name'] for c in parent['commands']]:
            raise HTTPException(400, '未知子命令')
    info = command_help(tuple(p.path))
    if info['commands'] or info['interactive']:
        raise HTTPException(400, '此操作需要交互终端；供应商/MCP/提示词请使用可视化编辑器')
    if not p.confirmed:
        raise HTTPException(400, '请确认操作')
    known = {f['name'] for f in info['fields']}
    if set(p.values) - known:
        raise HTTPException(400, '包含未知参数')
    args = list(p.path)
    for f in sorted(info['fields'], key=lambda f: not f.get('positional', False)):
        val = p.values.get(f['name'])
        if f['required'] and not val:
            raise HTTPException(400, '缺少参数 ' + f['name'])
        if val is None or val is False or val == '':
            continue
        if not f['value']:
            if val is not True:
                raise HTTPException(400, '开关参数格式错误')
            args.append(f['name'])
        else:
            vals = val if isinstance(val, list) else [val]
            if any(not isinstance(v, str) or '\x00' in v or (f.get('positional') and v.startswith('-')) for v in vals):
                raise HTTPException(400, '参数格式错误')
            for v in vals:
                args.extend([v] if f.get('positional') else [f['name'], v])
    return cli(args, app)


class Login(BaseModel):
    account_id: str = ''


def login_worker(job_id, account_id):
    proc = None
    try:
        args = [CC, '--app', 'codex', 'auth', 'login', '--json']
        if account_id:
            args += ['--account-id', account_id]
        proc = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True,
                                env={**os.environ, 'NO_COLOR': '1', 'TERM': 'dumb'})
        with JOB_LOCK:
            JOBS[job_id]['process'] = proc
            cancelled = JOBS[job_id]['cancelled']
        if cancelled:
            proc.terminate()
        def collect():
            for line in proc.stdout:
                with JOB_LOCK:
                    JOBS[job_id]['output'] = (JOBS[job_id]['output'] + line)[-65536:]
        reader = threading.Thread(target=collect, daemon=True)
        reader.start()
        try:
            code = proc.wait(timeout=600)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
            code = -1
            with JOB_LOCK:
                JOBS[job_id]['output'] += '\n登录等待超时，请重新发起。'
        reader.join(timeout=2)
        with JOB_LOCK:
            JOBS[job_id]['status'] = 'cancelled' if JOBS[job_id]['cancelled'] else 'done' if code == 0 else 'failed'
    except Exception:
        with JOB_LOCK:
            JOBS[job_id]['status'] = 'failed'
            JOBS[job_id]['output'] += '\n无法启动登录流程，请检查 cc-switch。'
    finally:
        if proc and proc.poll() is None:
            proc.kill()
            proc.wait()
        if proc and proc.stdout:
            proc.stdout.close()


@app.post('/api/auth/login')
def login(p: Login, app: str = 'codex'):
    if app != 'codex':
        raise HTTPException(400, '设备授权登录仅适用于 Codex')
    with JOB_LOCK:
        if any(j['status'] == 'running' for j in JOBS.values()):
            raise HTTPException(409, '已有登录流程进行中，请先完成或取消')
        for key in list(JOBS):
            if time.time() - JOBS[key]['created'] > 900:
                del JOBS[key]
        key = uuid.uuid4().hex
        JOBS[key] = {'status': 'running', 'output': '', 'cancelled': False, 'created': time.time(), 'process': None}
    threading.Thread(target=login_worker, args=(key, p.account_id), daemon=True).start()
    return {'ok': True, 'job_id': key}


@app.get('/api/jobs/{key}')
def job_status(key: str):
    with JOB_LOCK:
        job = JOBS.get(key)
        if not job:
            raise HTTPException(404, '登录流程不存在或服务已重启')
        return {'ok': True, 'status': job['status'], 'output': job['output']}


@app.post('/api/jobs/{key}/cancel')
def cancel_job(key: str):
    with JOB_LOCK:
        job = JOBS.get(key)
        if not job:
            raise HTTPException(404, '登录流程不存在')
        job['cancelled'] = True
        proc = job['process']
        if proc and proc.poll() is None:
            proc.terminate()
    return {'ok': True}


# Codex-first visual configuration. Only known keys are patched; other TOML
# statements, comments, provider metadata and credentials remain in place.
def codex_fields(cfg):
    try:
        doc = tomllib.loads(cfg.get('config') or '')
    except (ValueError, TypeError):
        raise HTTPException(400, '现有 Codex TOML 无效，请先在高级编辑中修复')
    provider = doc.get('model_provider', '')
    providers = doc.get('model_providers', {})
    route = providers.get(provider, {}) if isinstance(providers, dict) else {}
    auth = cfg.get('auth') if isinstance(cfg.get('auth'), dict) else {}
    return {'model': doc.get('model', ''), 'reasoning_effort': doc.get('model_reasoning_effort', ''),
            'verbosity': doc.get('model_verbosity', ''), 'provider_key': provider,
            'base_url': route.get('base_url', doc.get('openai_base_url', '')),
            'wire_api': route.get('wire_api', ''),
            'has_key': any(bool(v) for k, v in auth.items() if SECRET.search(k)) or bool(route.get('experimental_bearer_token') or route.get('http_headers'))}


def read_live_codex():
    try:
        fields = codex_fields({'config': CODEX_CONFIG.read_text(encoding='utf-8')})
        return {'available': True, **{k: fields[k] for k in ('model', 'reasoning_effort', 'verbosity', 'base_url', 'wire_api', 'provider_key')}}
    except (OSError, HTTPException, ValueError, TypeError, AttributeError):
        return {'available': False}


def verify_codex_sync(cfg, message):
    live, expected = read_live_codex(), codex_fields(cfg)
    keys = ('model', 'reasoning_effort', 'verbosity', 'base_url', 'wire_api', 'provider_key')
    if not live.get('available') or any((live.get(k) or '') != (expected.get(k) or '') for k in keys):
        raise HTTPException(409, message + '。请检查 Codex 初始化状态和 cc-switch 配置，重新读取后再次应用。')
    return live


def config_revision(raw):
    return hashlib.sha256(raw.encode()).hexdigest()


def codex_connection_revision(row):
    raw = row['settings_config']
    try:
        # cc-switch can reserialize the JSON envelope when applying a provider.
        settings = json.loads(raw)
    except (ValueError, TypeError):
        # Diagnostics can also compare damaged records.
        settings = raw
    return config_revision(json.dumps([row['id'], settings, row['name'], row['website_url'], row['notes']],
                                      ensure_ascii=False, sort_keys=True))


def codex_provider_row(con, pid):
    row = con.execute("SELECT * FROM providers WHERE app_type='codex' AND id=?", (pid,)).fetchone()
    if not row:
        raise HTTPException(404, 'Codex 连接不存在')
    return row


def require_codex_revision(row, revision):
    if codex_connection_revision(row) != revision:
        raise HTTPException(409, '配置已被其他操作更改，请重新加载')


def apply_saved_codex(pid, cfg, revision):
    receipt = {'saved': True, 'applied': False, 'revision': revision}
    try:
        code, _ = run_cc(['use', pid], 'codex')
    except HTTPException as exc:
        raise HTTPException(exc.status_code, {**receipt, 'stage': 'apply',
                            'error': '连接与模型配置已保存，但应用未完成。请重新读取或检查配置。'}) from exc
    if code:
        raise HTTPException(409, {**receipt, 'stage': 'apply',
                            'error': '连接与模型配置已保存，但应用失败。请检查配置后重新应用。'})
    try:
        live = verify_codex_sync(cfg, '模型配置已保存，但服务器文件配置尚未同步')
    except HTTPException as exc:
        raise HTTPException(409, {**receipt, 'stage': 'file_sync',
                            'error': '连接与模型配置已保存，但服务器文件配置尚未同步。请重新读取或检查配置。'}) from exc
    with database() as con:
        require_codex_revision(codex_provider_row(con, pid), revision)
    return live


def _header_path(header):
    try:
        value = tomllib.loads(header + '\n__cc_switch_marker__ = true\n')
        def locate(node, prefix=()):
            if isinstance(node, dict):
                if '__cc_switch_marker__' in node:
                    return prefix
                for key, child in node.items():
                    result = locate(child, (*prefix, key))
                    if result is not None:
                        return result
            if isinstance(node, list):
                for i, child in enumerate(node):
                    result = locate(child, (*prefix, i))
                    if result is not None:
                        return result
        return locate(value)
    except ValueError:
        return None


def patch_toml(text, path, key, value):
    """Patch one table scalar using the TOML parser to delimit statements."""
    lines = text.splitlines(keepends=True)
    section, insertion, first_header = (), None, len(lines)
    index = 0
    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if not stripped or stripped.startswith('#'):
            index += 1
            continue
        if stripped.startswith('['):
            if first_header == len(lines):
                first_header = index
            if section == path and insertion is None:
                insertion = index
            section = _header_path(line)
            index += 1
            continue
        end = index + 1
        parsed = None
        while end <= len(lines):
            try:
                parsed = tomllib.loads(''.join(lines[index:end]))
                break
            except ValueError:
                end += 1
        if parsed is None:
            raise HTTPException(400, '无法安全编辑此 TOML，请使用高级编辑')
        # A single TOML assignment may use a dotted key instead of a table.
        lhs = line.split('=', 1)[0].strip()
        try:
            assignment = tomllib.loads(lhs + ' = true')
            assignment_path = ()
            while isinstance(assignment, dict) and len(assignment) == 1:
                part, assignment = next(iter(assignment.items()))
                assignment_path += (part,)
        except ValueError:
            assignment_path = ()
        if section is not None and (*section, *assignment_path) == (*path, key):
            replacement = [] if value is None else [f'{lhs} = {json.dumps(value, ensure_ascii=False)}\n']
            lines[index:end] = replacement
            result = ''.join(lines)
            tomllib.loads(result)
            return result
        index = end
    if value is None:
        return text
    statement = f'{key} = {json.dumps(value, ensure_ascii=False)}\n'
    if path == ():
        insertion = first_header
    elif section == path:
        insertion = len(lines)
    if insertion is None:
        heading = '.'.join(json.dumps(part) for part in path)
        result = text.rstrip() + f'\n\n[{heading}]\n' + statement
    else:
        if insertion and not lines[insertion - 1].endswith('\n'):
            lines[insertion - 1] += '\n'
        lines.insert(insertion, statement)
        result = ''.join(lines)
    try:
        tomllib.loads(result)
    except ValueError:
        raise HTTPException(400, '此配置使用内联表，无法安全补充字段，请通过连接高级设置编辑')
    return result


class CodexModel(BaseModel):
    model: str = Field(min_length=1, max_length=200)
    name: str | None = Field(default=None, min_length=1, max_length=150)
    website_url: str | None = Field(default=None, max_length=2048)
    notes: str | None = Field(default=None, max_length=20000)
    reasoning_effort: str = Field(default='', max_length=40, pattern=r'^[a-z0-9_-]*$')
    verbosity: str = Field(default='', pattern=r'^(low|medium|high)?$')
    base_url: str = Field(default='', max_length=2048)
    wire_api: str = Field(default='', pattern=r'^(responses|chat|anthropic)?$')
    api_key: str = Field(default='', max_length=8192)
    revision: str = Field(min_length=64, max_length=64)
    activate: bool = False


@app.get('/api/codex/providers/{pid}/diagnostics')
def codex_diagnostics(pid: str):
    with database() as con:
        row = con.execute("SELECT * FROM providers WHERE app_type='codex' AND id=?", (pid,)).fetchone()
    if not row:
        raise HTTPException(404, 'Codex 连接不存在')
    try:
        cfg = json.loads(row['settings_config'])
    except (ValueError, TypeError):
        cfg = None
    result = inspect_codex_config(cfg, CODEX_CONFIG, bool(row['is_current']))
    with database() as con:
        after = con.execute("SELECT * FROM providers WHERE app_type='codex' AND id=?", (pid,)).fetchone()
    if not after or codex_connection_revision(row) != codex_connection_revision(after) or row['is_current'] != after['is_current']:
        raise HTTPException(409, '检查期间配置已变化，请重新检查')
    return {'ok': True, 'id': pid, 'name': row['name'], 'is_current': bool(row['is_current']),
            'checked_at': time.time(), **result}


@app.get('/api/codex/providers/{pid}/model')
def get_codex_model(pid: str):
    with database() as con:
        row = con.execute("SELECT * FROM providers WHERE app_type='codex' AND id=?", (pid,)).fetchone()
    if not row:
        raise HTTPException(404, 'Codex 连接不存在')
    cfg = json.loads(row['settings_config'])
    fields = codex_fields(cfg)
    with database() as con:
        catalog = read_catalog(con, pid, cfg)
    return {'ok': True, 'id': pid, 'name': row['name'], 'is_current': bool(row['is_current']),
            'catalog': catalog,
            'website_url': row['website_url'] or '', 'notes': row['notes'] or '', 'connection_metadata': True,
            'revision': codex_connection_revision(row), 'fields': fields, 'live': read_live_codex()}


@app.put('/api/codex/providers/{pid}/model')
def save_codex_model(pid: str, p: CodexModel):
    from urllib.parse import urlsplit
    model, endpoint = p.model.strip(), p.base_url.strip()
    if not model or any(ord(c) < 32 for c in model):
        raise HTTPException(400, '请输入有效的模型名称')
    if p.name is not None and (not p.name.strip() or any(ord(c) < 32 for c in p.name)):
        raise HTTPException(400, '请输入有效的连接名称')
    if p.website_url and p.website_url.strip():
        try:
            website = urlsplit(p.website_url.strip())
        except ValueError:
            raise HTTPException(400, '网站地址格式无效')
        if website.scheme not in ('http', 'https') or not website.hostname or website.username or website.password:
            raise HTTPException(400, '网站须为有效的 http(s) 地址，且不能包含登录凭据')
    if endpoint:
        try:
            url = urlsplit(endpoint)
        except ValueError:
            raise HTTPException(400, 'API 地址格式无效')
        if url.scheme not in ('https', 'http') or not url.hostname or url.username or url.password:
            raise HTTPException(400, 'API 地址须为有效的 http(s) 地址，且不能包含登录凭据')
    with LOCK:
        with database() as con:
            row = codex_provider_row(con, pid)
        raw = row['settings_config']
        require_codex_revision(row, p.revision)
        name = p.name.strip() if p.name is not None else row['name']
        website_url = p.website_url.strip() if p.website_url is not None else row['website_url']
        notes = p.notes if p.notes is not None else row['notes']
        cfg = json.loads(raw)
        original = codex_fields(cfg)
        text = cfg.get('config') or ''
        for key, value in [('model', model), ('model_reasoning_effort', p.reasoning_effort or None), ('model_verbosity', p.verbosity or None)]:
            text = patch_toml(text, (), key, value)
        provider = original['provider_key']
        if endpoint and not provider and not tomllib.loads(text).get('openai_base_url'):
            provider = 'custom'
            text = patch_toml(text, (), 'model_provider', provider)
            text = patch_toml(text, ('model_providers', provider), 'name', name)
            text = patch_toml(text, ('model_providers', provider), 'requires_openai_auth', True)
        if provider:
            path = ('model_providers', provider)
            text = patch_toml(text, path, 'base_url', endpoint or None)
            text = patch_toml(text, path, 'wire_api', p.wire_api or None)
        elif endpoint or original['base_url']:
            text = patch_toml(text, (), 'openai_base_url', endpoint or None)
        if p.api_key.strip():
            key = p.api_key.strip()
            parsed = tomllib.loads(text)
            route = parsed.get('model_providers', {}).get(provider, {})
            if route.get('experimental_bearer_token'):
                text = patch_toml(text, ('model_providers', provider), 'experimental_bearer_token', key)
            else:
                auth = cfg.setdefault('auth', {})
                if not isinstance(auth, dict):
                    auth = cfg['auth'] = {}
                field = 'ANTHROPIC_AUTH_TOKEN' if p.wire_api == 'anthropic' else 'OPENAI_API_KEY'
                auth[field] = key
        cfg['config'] = text
        backup()
        with database(True) as con:
            changed = con.execute("UPDATE providers SET settings_config=?,name=?,website_url=?,notes=? "
                                  "WHERE app_type='codex' AND id=? AND settings_config=? AND name IS ? AND website_url IS ? AND notes IS ?",
                                  (json.dumps(cfg, ensure_ascii=False), name, website_url, notes, pid, raw,
                                   row['name'], row['website_url'], row['notes'])).rowcount
            if not changed:
                raise HTTPException(409, '配置已被其他操作更改，请重新加载后再保存')
            saved_row = codex_provider_row(con, pid)
            revision = codex_connection_revision(saved_row)
        applied = bool(saved_row['is_current']) or p.activate
        live = apply_saved_codex(pid, cfg, revision) if applied else read_live_codex()
    return {'ok': True, 'saved': True, 'applied': applied, 'revision': revision, 'stage': 'verified' if applied else 'saved',
            'message': '连接与模型配置已保存并更新服务器配置文件' if applied else '连接与模型配置已保存', 'live': live}


@app.post('/api/codex/providers/{pid}/models')
def codex_remote_models(pid: str):
    with database() as con:
        row = con.execute("SELECT settings_config FROM providers WHERE app_type='codex' AND id=?", (pid,)).fetchone()
    if not row:
        raise HTTPException(404, 'Codex 连接不存在')
    cfg = json.loads(row['settings_config'])
    code, output = run_cc(['provider', 'fetch-models', pid], 'codex', timeout=45)
    models = []
    if code == 0:
        for line in output.splitlines():
            match = re.match(r'^\s*[│┃|]\s*\d+\s*[┆│┃|]\s*([^│┃|]+?)\s*[│┃|]', line)
            if match and match[1].strip() not in models:
                models.append(match[1].strip())
    else:
        # 回退:CLI 不识别的目录形状(如智谱 {"models":[...]})改由面板直连拉取
        toml = cfg.get('config', '') or ''
        m_base = re.search(r'base_url\s*=\s*"([^"]+)"', toml)
        m_wire = re.search(r'wire_api\s*=\s*"([^"]+)"', toml)
        auth = cfg.get('auth') or {}
        key = next((v for v in auth.values() if isinstance(v, str) and len(v) >= 20), '')
        if not (m_base and m_wire and key):
            raise HTTPException(400, output or '未能获取可用模型')
        try:
            models = connection_validation.fetch_models(m_base.group(1), key, m_wire.group(1))
            output = f"{output}\n(已通过面板直连回退获取 {len(models)} 个模型)"
        except connection_validation.ValidationError as exc:
            detail = f": {exc.detail}" if getattr(exc, 'detail', None) else ''
            raise HTTPException(400, f"{output or '未能获取可用模型'}（{exc.category}{detail}）")
    updated_at = None
    if models:
        with LOCK:
            backup()
            with database(True) as con:
                con.execute('BEGIN IMMEDIATE')
                current = con.execute("SELECT settings_config FROM providers WHERE app_type='codex' AND id=?", (pid,)).fetchone()
                if not current or catalog_scope(json.loads(current['settings_config'])) != catalog_scope(cfg):
                    raise HTTPException(409, '连接地址或凭据已变化，请重新读取后再同步模型列表')
                updated_at = int(time.time())
                write_catalog(con, pid, cfg, models, updated_at)
    return {'ok': True, 'models': models, 'output': output, 'saved': bool(models), 'updated_at': updated_at}
