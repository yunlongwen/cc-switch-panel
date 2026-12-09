"""Multi-agent cc-switch control plane. Bind to loopback behind authenticated Nginx."""
import functools
import hashlib
import json
import os
import re
import select
import shutil
import sqlite3
import stat
import subprocess
import threading
import tempfile
import uuid
import tomllib
import time

import models_json_manager as models_file
from pathlib import Path
from contextlib import contextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from runtime_info import load_runtime
from panel_settings import Settings, normalize_origin
from model_catalog import catalog_scope, read_catalog, write_catalog
from codex_diagnostics import inspect_codex_config
import codex_connection_validation as connection_validation
import skill_marketplace as marketplace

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
        if isinstance(detail.get('field'), str):
            body['field'] = detail['field']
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
    return {'ok': True, 'items': [redact(dict(r)) if kind != 'mcp' else {**dict(r), 'server_config': mask_mcp_config(json.loads(r['server_config']))} for r in rows]}


class McpIdentity(BaseModel):
    id: str = Field(min_length=1, max_length=160, pattern=r'^[a-zA-Z0-9_.:/-]+$')


class CodexMcp(McpIdentity):
    name: str = Field(min_length=1, max_length=150)
    description: str = ''
    config: dict
    enabled_codex: bool
    create: bool


@app.exception_handler(RequestValidationError)
async def validation_error(req, exc):
    if req.url.path == '/api/commands':
        body = {'ok': False, 'error': '请检查命令路径和参数格式'}
        for error in exc.errors():
            loc = error.get('loc', ())
            if loc[:2] == ('body', 'values') and len(loc) > 2 and isinstance(loc[2], str):
                if re.fullmatch(r'--[\w-]+|<[\w.-]+>|\[[\w.-]+\]', loc[2]):
                    body['field'] = loc[2]
                break
        return JSONResponse(body, status_code=422)
    if req.url.path in ('/api/codex/mcp', '/api/codex/mcp/sync'):
        # Validation errors can include the request body, including raw credentials.
        return JSONResponse({'ok': False, 'error': '请检查 MCP 服务的标识、名称和配置格式'}, status_code=422)
    return await request_validation_exception_handler(req, exc)


def mask_mcp_config(config):
    masked = redact(config)
    for key in ('env', 'headers', 'http_headers'):
        if isinstance(config.get(key), dict):
            masked[key] = {name: MASK for name in config[key]}
    # Arguments and URLs can carry positional tokens independent of their names.
    if config.get('args'):
        masked['args'] = MASK
    url = config.get('url')
    if isinstance(url, str) and any(char in url for char in ('@', '?', '#')):
        masked['url'] = MASK
    return masked


def live_mcp_servers():
    try:
        with Path(CODEX_CONFIG).open('rb') as source:
            servers = tomllib.load(source).get('mcp_servers', {})
        return servers if isinstance(servers, dict) else None
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        return None


def mcp_sync_status(server_id, config, enabled, servers):
    if servers is None:
        return 'unverified'
    if not enabled:
        return 'mismatch' if server_id in servers else 'matched'
    expected = {k: v for k, v in config.items() if k != 'type'}
    if config.get('url') and 'headers' in expected:
        expected['http_headers'] = expected.pop('headers')
    # The CLI omits empty standard transport fields when generating Codex TOML.
    for key in ('args', 'env', 'http_headers'):
        if expected.get(key) in ([], {}):
            expected.pop(key)
    return 'matched' if servers.get(server_id) == expected else 'mismatch'


def cli_home():
    return Path(os.environ.get('CC_SWITCH_TEST_HOME') or Path.home())


def cli_config_dir():
    return Path(os.environ.get('CC_SWITCH_CONFIG_DIR') or cli_home() / '.cc-switch')


def panel_skills_dir():
    return Path(os.environ.get('CODEX_HOME') or Path.home() / '.codex').expanduser() / 'skills'


def codex_resource_write_error(kind):
    # cc-switch uses its own database and Codex directory settings for these CLI commands.
    root = cli_config_dir()
    try:
        if not root.is_absolute() or Path(DB).resolve() != (root / 'cc-switch.db').resolve():
            return '面板与 cc-switch 使用的数据库不同。请核对 CC_SWITCH_DB 和 CC_SWITCH_CONFIG_DIR。'
        try:
            settings = json.loads((root / 'settings.json').read_text(encoding='utf-8'))
        except FileNotFoundError:
            settings = {}
        cli_codex = Path(settings.get('codexConfigDir') or cli_home() / '.codex')
        name, target = ('skills', panel_skills_dir()) if kind == 'skills' else ('config.toml', Path(CODEX_CONFIG))
        if not cli_codex.is_absolute() or (cli_codex / name).resolve() != target.resolve():
            return '面板与 cc-switch 使用的 Codex 路径不同。请核对面板的 Codex 路径和 cc-switch 的 codexConfigDir。'
    except (OSError, ValueError, TypeError, AttributeError, RuntimeError):
        return '无法核对 cc-switch 的数据库或 Codex 路径，请检查服务账户的 settings.json 和目录权限。'
    return None


def check_resource_paths(kind):
    if error := codex_resource_write_error(kind):
        raise HTTPException(409, error)


@app.get('/api/codex/mcp')
def codex_mcp_servers():
    with LOCK, database() as con:
        rows = con.execute('SELECT id,name,description,server_config,enabled_codex FROM mcp_servers ORDER BY name,id')
        servers = live_mcp_servers()
        items = []
        for row in rows:
            cfg = json.loads(row['server_config'])
            enabled = bool(row['enabled_codex'])
            items.append({'id': row['id'], 'name': row['name'], 'description': row['description'],
                          'enabled_codex': enabled, 'server_config': mask_mcp_config(cfg),
                          'sync_status': mcp_sync_status(row['id'], cfg, enabled, servers)})
    return {'ok': True, 'items': items, 'write_error': codex_resource_write_error('mcp')}


def sync_codex_mcp(server_id, cfg, enabled):
    status = 'unverified'
    synced = False
    if live_mcp_servers() is None:
        message = '已保存；请检查 Codex 配置文件的格式和权限后重试'
    else:
        action = 'enable' if enabled else 'disable'
        try:
            code, _ = run_cc(['mcp', action, '--apps', 'codex', '--', server_id], 'codex')
        except HTTPException:
            code = 1
        status = mcp_sync_status(server_id, cfg, enabled, live_mcp_servers())
        synced = code == 0 and status == 'matched'
        if code:
            message = '已保存；Codex 同步命令未完成，可重试同步'
        elif not synced:
            message = '已保存；Codex 配置文件尚未核对通过，可重试同步'
        else:
            message = '已保存并核对 Codex 配置文件'
    return {'ok': True, 'saved': True, 'synced': synced, 'sync_status': status, 'message': message}


def validate_mcp_config(cfg):
    transport = [key for key in ('command', 'url') if key in cfg]
    if len(transport) != 1 or not isinstance(cfg[transport[0]], str) or not cfg[transport[0]].strip():
        raise HTTPException(400, 'MCP 配置需要指定一个非空 command 或 url')
    if 'args' in cfg and (not isinstance(cfg['args'], list) or not all(isinstance(v, str) for v in cfg['args'])):
        raise HTTPException(400, 'args 必须是字符串数组')
    for key in ('env', 'headers', 'http_headers'):
        if key in cfg and (not isinstance(cfg[key], dict) or not all(isinstance(v, str) for v in cfg[key].values())):
            raise HTTPException(400, '环境变量和请求头需要使用字符串值')
    if 'url' in cfg and 'headers' in cfg and 'http_headers' in cfg:
        raise HTTPException(400, '仅可设置 headers 或 http_headers 其中一项')


@app.put('/api/codex/mcp')
def save_codex_mcp(p: CodexMcp):
    if not p.name.strip():
        raise HTTPException(400, '名称不能为空')
    with LOCK:
        check_resource_paths('mcp')
        with database(True) as con:
            row = con.execute('SELECT server_config FROM mcp_servers WHERE id=?', (p.id,)).fetchone()
            if p.create and (row or p.id in (live_mcp_servers() or {})):
                raise HTTPException(409, '服务标识已存在')
            if not p.create and not row:
                raise HTTPException(404, '找不到已保存的 MCP 服务')
            cfg = merge_secret(p.config, json.loads(row['server_config']) if row else {})
            validate_mcp_config(cfg)
            if 'url' in cfg and 'type' not in cfg:
                cfg['type'] = 'http'
            backup()
            params = (p.name.strip(), p.description, json.dumps(cfg), p.enabled_codex, p.id)
            if p.create:
                con.execute('INSERT INTO mcp_servers(name,description,server_config,enabled_codex,id) VALUES(?,?,?,?,?)', params)
            else:
                con.execute('UPDATE mcp_servers SET name=?,description=?,server_config=?,enabled_codex=? WHERE id=?', params)
        return sync_codex_mcp(p.id, cfg, p.enabled_codex)


@app.post('/api/codex/mcp/sync')
def retry_codex_mcp(p: McpIdentity):
    with LOCK:
        check_resource_paths('mcp')
        with database() as con:
            row = con.execute('SELECT server_config,enabled_codex FROM mcp_servers WHERE id=?', (p.id,)).fetchone()
        if not row:
            raise HTTPException(404, '找不到已保存的 MCP 服务')
        return sync_codex_mcp(p.id, json.loads(row['server_config']), bool(row['enabled_codex']))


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


SCOPE_READ_ONLY = {
    ('skills', 'list'), ('skills', 'discover'), ('skills', 'info'), ('skills', 'check-updates'),
    ('skills', 'repos', 'list'),
    ('mcp', 'list'), ('mcp', 'validate'),
    ('prompts', 'list'), ('prompts', 'current'), ('prompts', 'live'), ('prompts', 'show'),
    ('prompts', 'templates', 'list'), ('prompts', 'templates', 'show'), ('prompts', 'system', 'show'),
    ('provider', 'list'), ('provider', 'current'), ('provider', 'speedtest'),
    ('provider', 'stream-check'), ('provider', 'fetch-models'), ('provider', 'quota'),
    ('provider', 'usage-query'), ('provider', 'export'),
    ('auth', 'status'), ('auth', 'list'),
    ('config', 'show'), ('config', 'path'), ('config', 'validate'), ('config', 'export'),
    ('config', 'common', 'show'), ('config', 'common', 'format'), ('config', 'common', 'extract'),
    ('config', 'webdav', 'show'), ('config', 'webdav', 'check-connection'),
    ('config', 's3', 'show'), ('config', 's3', 'check-connection'),
    ('config', 'openclaw', 'path'), ('config', 'openclaw', 'health'),
    ('proxy', 'show'),
    ('settings', 'show'), ('settings', 'visible-apps', 'show'),
    ('settings', 'claude-onboarding', 'show'), ('settings', 'claude-plugin', 'show'),
    ('settings', 'codex-auth-preservation', 'show'), ('settings', 'codex-history', 'show'),
    ('settings', 'outbound-proxy', 'show'),
    ('failover', 'show'), ('failover', 'list'), ('failover', 'available'),
    ('sessions', 'list'), ('sessions', 'show'), ('sessions', 'messages'), ('sessions', 'search'),
    ('daemon', 'status'), ('daemon', 'logs'),
    ('env', 'check'), ('env', 'list'), ('env', 'tools'),
    ('hermes', 'memory', 'show'), ('hermes', 'memory', 'limits'),
}
SCOPE_AGENT = {
    ('skills', 'enable'), ('skills', 'disable'), ('skills', 'set-apps'), ('skills', 'sync'),
    ('prompts', 'activate'), ('prompts', 'deactivate'), ('prompts', 'import'),
    ('prompts', 'rename'), ('prompts', 'delete'),
    ('prompts', 'system', 'edit'), ('prompts', 'system', 'delete'),
    ('prompts', 'templates', 'create'), ('prompts', 'templates', 'edit'), ('prompts', 'templates', 'delete'),
    ('provider', 'switch'), ('provider', 'add'), ('provider', 'edit'), ('provider', 'delete'),
    ('provider', 'duplicate'), ('provider', 'import-live'), ('provider', 'remove-from-config'),
    ('provider', 'set-default'),
    ('auth', 'login'), ('auth', 'default'), ('auth', 'remove'), ('auth', 'logout'), ('auth', 'reset-quota'),
    ('failover', 'enable'), ('failover', 'disable'), ('failover', 'add'), ('failover', 'remove'),
    ('failover', 'move'), ('failover', 'clear'),
    ('sessions', 'delete'), ('sessions', 'sync-usage'),
    ('hermes', 'memory', 'set'), ('hermes', 'memory', 'clear'),
    ('hermes', 'memory', 'enable'), ('hermes', 'memory', 'disable'),
    ('deeplink',),
}
SCOPE_SHARED = {
    ('skills', 'install'), ('skills', 'update'), ('skills', 'uninstall'), ('skills', 'import-from-apps'),
    ('skills', 'repos', 'add'), ('skills', 'repos', 'remove'),
    ('skills', 'repos', 'enable'), ('skills', 'repos', 'disable'),
    ('mcp', 'add'), ('mcp', 'edit'), ('mcp', 'delete'), ('mcp', 'enable'),
    ('mcp', 'disable'), ('mcp', 'set-apps'), ('mcp', 'sync'), ('mcp', 'import'),
    ('config', 'import'), ('config', 'restore'), ('config', 'reset'), ('config', 'backup'),
    ('config', 'common', 'set'), ('config', 'common', 'clear'),
    ('config', 'webdav', 'set'), ('config', 'webdav', 'clear'), ('config', 'webdav', 'upload'),
    ('config', 'webdav', 'download'), ('config', 'webdav', 'migrate-v1-to-v2'),
    ('config', 's3', 'set'), ('config', 's3', 'clear'), ('config', 's3', 'upload'),
    ('config', 's3', 'download'),
    ('config', 'openclaw', 'dir'), ('config', 'openclaw', 'env'), ('config', 'openclaw', 'tools'),
    ('config', 'openclaw', 'agents'), ('config', 'openclaw', 'workspace'), ('config', 'openclaw', 'memory'),
    ('proxy', 'enable'), ('proxy', 'disable'), ('proxy', 'config'), ('proxy', 'serve'),
    ('settings', 'visible-apps', 'mode'), ('settings', 'visible-apps', 'enable'),
    ('settings', 'visible-apps', 'disable'), ('settings', 'visible-apps', 'set'),
    ('settings', 'claude-onboarding', 'skip'), ('settings', 'claude-onboarding', 'require'),
    ('settings', 'claude-plugin', 'enable'), ('settings', 'claude-plugin', 'disable'),
    ('settings', 'codex-auth-preservation', 'enable'), ('settings', 'codex-auth-preservation', 'disable'),
    ('settings', 'codex-history', 'enable'), ('settings', 'codex-history', 'disable'),
    ('settings', 'codex-history', 'migrate-existing'), ('settings', 'codex-history', 'restore'),
    ('settings', 'outbound-proxy', 'set'), ('settings', 'outbound-proxy', 'clear'),
    ('daemon', 'start'), ('daemon', 'stop'),
}
SCOPE_SUMMARY = {
    'read_only': '只读查询，不会修改配置',
    'agent': '仅影响当前 Agent',
    'shared': '共享资源或全局设置，可能影响多个 Agent',
    'unknown': '无法确定影响范围，请核对 CLI 原生帮助',
}


def command_scope(path):
    for scope, paths in (('read_only', SCOPE_READ_ONLY), ('agent', SCOPE_AGENT),
                         ('shared', SCOPE_SHARED)):
        if path in paths:
            return scope, SCOPE_SUMMARY[scope]
    return 'unknown', SCOPE_SUMMARY['unknown']


@functools.lru_cache(maxsize=512)
def command_help(path: tuple):
    if path and (path[0] not in GROUPS or len(path) > 5 or any(not re.fullmatch(r'[a-z][a-z0-9-]*', x) for x in path)):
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
    if not path:
        return {'ok': True, 'commands': [group for group in commands if group['name'] in GROUPS]}
    interactive = (path[0] == 'auth' and path[-1] in ('login', 'add')) or (path[0] == 'mcp' and path[-1] in ('add', 'edit')) or (path[0] == 'provider' and path[-1] == 'edit') or (path[0] == 'prompts' and path[-1] in ('create', 'edit')) or path[-1] in ('serve', 'watch', 'follow')
    info = {'ok': True, 'path': list(path), 'help': out, 'commands': commands, 'fields': fields, 'interactive': interactive}
    scopes = {('skills', 'list'): 'read_only', ('skills', 'disable'): 'agent', ('skills', 'uninstall'): 'shared'}
    if path in scopes:
        info['scope'] = scopes[path]
    return info


@app.get('/api/commands')
def commands(path: str = ''):
    root = command_help(())
    if not path:
        return root
    parts = tuple(path.split('/'))
    groups = [group['name'] for group in root['commands']]
    if parts[0] not in groups:
        raise HTTPException(400, '当前 cc-switch 不支持此命令分组')
    return {**command_help(parts), 'groups': groups}


SKILL_ACTIONS = ('discover', 'enable', 'disable', 'sync', 'install', 'update', 'uninstall')


def skill_directories(available):
    live = panel_skills_dir()
    source = cli_config_dir() / 'skills'
    if 'storage-location' in available:
        try:
            code, location = run_cc(['skills', 'storage-location'], timeout=10)
        except HTTPException:
            return None, live
        source = {'cc-switch': source, 'unified': cli_home() / '.agents/skills'}.get(location) if code == 0 else None
    return source, live


def skill_file_status(root, directory):
    if root is None or not valid_skill_directory(directory):
        return 'unverified'
    path = root / directory
    try:
        path.lstat()
    except FileNotFoundError:
        return 'absent'
    except OSError:
        return 'unverified'
    try:
        return 'present' if stat.S_ISREG((path / 'SKILL.md').stat().st_mode) else 'unverified'
    except OSError:
        return 'unverified'


def valid_skill_directory(directory):
    return isinstance(directory, str) and directory not in ('', '.', '..') and Path(directory).name == directory


def installed_skills(roots):
    source_root, live_root = roots
    with database() as con:
        rows = con.execute('SELECT * FROM skills ORDER BY name,id').fetchall()
    items = []
    for row in rows:
        r = dict(row)
        directory = r['directory']
        source = f"{r['repo_owner']}/{r['repo_name']}" if r.get('repo_owner') and r.get('repo_name') else None
        items.append({'id': r['id'], 'name': r['name'], 'description': r.get('description') or '',
                      'directory': directory, 'installed': True, 'enabled_codex': bool(r['enabled_codex']),
                      'source': source, 'branch': r.get('repo_branch') if source else None,
                      'other_apps': [k[8:] for k,v in r.items() if k.startswith('enabled_') and k != 'enabled_codex' and v],
                      'source_status': skill_file_status(source_root, directory),
                      'live_status': skill_file_status(live_root, directory)})
    return items


def skill_commands():
    return {c['name'] for c in command_help(('skills',))['commands']}


@app.get('/api/codex/skills')
def codex_skills():
    with LOCK:
        write_error = codex_resource_write_error('skills')
        try:
            available = set() if write_error else skill_commands()
        except HTTPException:
            available = set()
        roots = (None, panel_skills_dir()) if write_error else skill_directories(available)
        return {'ok': True, 'write_error': write_error,
                'capabilities': {'marketplace': True, **{a: a in available for a in SKILL_ACTIONS}},
                'items': installed_skills(roots)}


class SkillRequest(BaseModel):
    spec: str = Field(default='', max_length=512)


class MarketSkillRequest(BaseModel):
    source: str = Field(max_length=150)
    skillId: str = Field(max_length=128)
    name: str | None = Field(default=None, min_length=1, max_length=200)


@app.get('/api/codex/skills/marketplace')
def search_skill_marketplace(q: str):
    return {'ok': True, 'items': marketplace.search(q.strip())}


def same_skill_entry(source, live):
    """Compare copies without following links embedded in a skill."""
    mode = source.lstat().st_mode
    if live.lstat().st_mode != mode:
        return False
    if stat.S_ISLNK(mode):
        return source.readlink() == live.readlink()
    if stat.S_ISDIR(mode):
        names = set(os.listdir(source))
        return names == set(os.listdir(live)) and all(same_skill_entry(source / n, live / n) for n in names)
    if not stat.S_ISREG(mode):
        return False
    with source.open('rb') as original, live.open('rb') as copy:
        while chunk := original.read(65536):
            if copy.read(len(chunk)) != chunk:
                return False
        return not copy.read(1)


def managed_skill_target(source, live):
    try:
        if source.is_symlink() or not source.is_dir():
            return False
        if live.is_symlink():
            return live.resolve(strict=True) == source.resolve(strict=True)
        return not source.samefile(live) and same_skill_entry(source, live)
    except (OSError, RuntimeError):
        return False


def skill_verified(item, roots):
    if item['source_status'] != 'present':
        return False
    if not item['enabled_codex']:
        return item['live_status'] == 'absent'
    return item['live_status'] == 'present' and managed_skill_target(*(root / item['directory'] for root in roots))


def shared_skill_destinations():
    home = cli_home()
    defaults = {'claude': '.claude', 'gemini': '.gemini', 'opencode': '.config/opencode',
                'hermes': '.hermes', 'pi': '.pi/agent'}
    try:
        try:
            settings = json.loads((cli_config_dir() / 'settings.json').read_text(encoding='utf-8'))
        except FileNotFoundError:
            settings = {}
        defaults['hermes'] = os.environ.get('HERMES_HOME') or defaults['hermes']
        defaults['pi'] = os.environ.get('PI_CODING_AGENT_DIR') or defaults['pi']
        if os.environ.get('CLAUDE_CONFIG_DIR'):
            settings['claudeConfigDir'] = os.environ['CLAUDE_CONFIG_DIR']
        targets = {app: Path(settings.get(app + 'ConfigDir') or home / directory) / 'skills'
                   for app, directory in defaults.items()}
        if not all(root.is_absolute() for root in targets.values()):
            raise ValueError()
        return targets
    except (OSError, ValueError, TypeError, AttributeError):
        raise HTTPException(409, '无法核对其他 Agent 的 Skills 目录。请检查 cc-switch 路径设置。') from None


def check_skill_targets(action, spec, rows, current, roots):
    source_root, codex_root = roots
    if source_root is None:
        raise HTTPException(409, '无法核对共享 Skills 安装目录，请检查存储位置。')
    destinations = {'codex': codex_root}
    if action in ('update', 'uninstall'):
        destinations.update(shared_skill_destinations())
    if action == 'install':
        directory = spec.split(':')[1]
        if any(i['directory'] == directory for i in rows) or skill_file_status(source_root, directory) != 'absent':
            raise HTTPException(409, '已存在同名安装。请核对安装记录或选择更新。')
        relevant = [{'directory': directory, 'enabled_codex': False, 'other_apps': []}]
    else:
        relevant = rows if action == 'sync' else [current]
    for item in relevant:
        directory = item['directory']
        if not valid_skill_directory(directory) or sum(r['directory'] == directory for r in rows) > 1:
            raise HTTPException(409, '存在无法核对归属的 Skills 目录，请检查安装记录。')
        source = source_root / directory
        if action != 'install' and (source.is_symlink() or item['source_status'] != 'present'):
            raise HTTPException(409, '无法核对共享 Skill 安装，请检查安装目录和文件。')
        for agent_name, root in destinations.items():
            if skill_file_status(root, directory) == 'absent':
                continue
            enabled = item['enabled_codex'] if agent_name == 'codex' else agent_name in item['other_apps']
            if not enabled or not managed_skill_target(source, root / directory):
                raise HTTPException(409, f'{agent_name} 的同名目录含未托管或已修改的文件。请先核对并移走需保留的目录，再重试。')
    return destinations


def market_install_roots(key):
    check_resource_paths('skills')
    available = skill_commands()
    if not {'install', 'enable'} <= available:
        raise HTTPException(400, '当前 cc-switch 不支持安装并启用市场技能')
    roots = skill_directories(available)
    rows = installed_skills(roots)
    check_skill_targets('install', key, rows, None, roots)
    if any(row['id'] == key for row in rows):
        raise HTTPException(409, '该市场技能已有安装记录')
    return roots


@app.post('/api/codex/skills/marketplace/install')
def install_market_skill(p: MarketSkillRequest):
    if not marketplace.valid_identity(p.source, p.skillId):
        raise HTTPException(400, '请选择有效的 GitHub 仓库和技能名称')
    key = f'{p.source}:{p.skillId}'
    with LOCK:
        market_install_roots(key)
    try:
        with tempfile.TemporaryDirectory(prefix='ccswitch-market-') as temporary:
            stage = Path(temporary)
            metadata = marketplace.prepare(p.source, p.name or p.skillId, stage)
            with LOCK:
                roots = market_install_roots(key)
                return apply_market_skill(key, p, stage, metadata, roots)
    except OSError as error:
        raise HTTPException(503, '无法暂存或写入技能文件，请检查磁盘空间与服务权限') from error


def apply_market_skill(key, p, stage, metadata, roots):
    branch, readme, description, digest = metadata
    owner, repo = p.source.split('/')
    source, live = (root / p.skillId for root in roots)
    backup()
    # Commit the complete, disabled installation before asking the CLI to project it.
    # A service interruption during the CLI step leaves a normal, recoverable record.
    source.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=source.parent, prefix='.market-') as staging:
        prepared = Path(staging) / p.skillId
        shutil.copytree(stage, prepared)
        placed = False
        try:
            with database(write=True) as con:
                con.execute('BEGIN IMMEDIATE')
                if con.execute('SELECT 1 FROM skills WHERE id=? OR directory=?', (key, p.skillId)).fetchone():
                    raise HTTPException(409, '已存在同名安装，请刷新列表')
                if any(os.path.lexists(path) for path in (source, live)):
                    raise HTTPException(409, '同名技能目录已存在，请刷新列表')
                con.execute('''INSERT INTO skills (id,name,directory,description,repo_owner,repo_name,
                               repo_branch,readme_url,content_hash,installed_at,enabled_codex)
                               VALUES (?,?,?,?,?,?,?,?,?,?,0)''',
                            (key,p.name or p.skillId,p.skillId,description,owner,repo,branch,readme,digest,int(time.time())))
                inserted = dict(con.execute('SELECT * FROM skills WHERE id=?', (key,)).fetchone())
                prepared.rename(source)
                placed = True
        except Exception:
            if placed:
                source.rename(prepared)
            raise
        try:
            output = run_skill_command(['skills', 'enable', '--', key])
            installed = next((i for i in installed_skills(roots) if i['id'] == key), None)
            if not (installed and installed['source'] == p.source and installed['enabled_codex']
                    and not installed['other_apps'] and skill_verified(installed, roots)):
                raise HTTPException(409, {'stage':'file_sync','error':'安装记录或 Codex 文件未通过核验，请刷新列表'})
        except Exception:
            # Only roll back this install. Leave concurrently modified files and records for inspection.
            with database(write=True) as con:
                con.execute('BEGIN IMMEDIATE')
                row = con.execute('SELECT * FROM skills WHERE id=?', (key,)).fetchone()
                if (row and all(row[k] == v for k,v in inserted.items() if k != 'enabled_codex')
                        and not source.is_symlink() and managed_skill_target(stage, source)
                        and (not os.path.lexists(live) or managed_skill_target(source, live))):
                    if live.is_symlink():
                        live.unlink()
                    elif live.exists():
                        shutil.rmtree(live)
                    source.rename(prepared)
                    con.execute('DELETE FROM skills WHERE id=?', (key,))
            raise
    return {'ok': True, 'stage':'verified', 'message':'已安装并核对 Codex 技能文件', 'output':output}


@app.post('/api/codex/skills/{action}')
def codex_skill_action(action: str, p: SkillRequest):
    return apply_codex_skill_action(action, p.spec.strip())


def apply_codex_skill_action(action, spec, workbench_field=None):
    with LOCK:
        check_resource_paths('skills')
        available = skill_commands()
        if action not in SKILL_ACTIONS or action not in available:
            raise HTTPException(400, '当前 cc-switch 不支持此 Skills 操作')
        if action == 'sync' and spec:
            raise HTTPException(400, '同步操作面向 Codex 的全部已启用 Skills')
        if action == 'discover':
            output = run_skill_command(['skills', action] + (['--', spec] if spec else []))
            return {'ok': True, 'stage': 'completed', 'message': '已查询启用的仓库', 'output': output}
        roots = skill_directories(available)
        before = installed_skills(roots)
        current = next((i for i in before if i['id'] == spec), None)
        if workbench_field:
            matches = [i for i in before if spec in (i['id'], i['directory'])]
            if not matches:
                raise HTTPException(400, {'field': workbench_field, 'error': '找不到对应的已安装技能，请核对目录或 ID'})
            current = matches[0]
            if len(matches) != 1 or any(i is not current and i['directory'] == current['id'] for i in before):
                raise HTTPException(409, {'field': workbench_field, 'error': '技能目录或 ID 匹配多个安装记录，请核对目标'})
            spec = current['id']
        if action == 'install':
            if not re.fullmatch(r'[\w.-]+/[\w.-]+:[\w.-]+', spec) or any(
                    part in ('.','..') for part in re.split(r'[/:]', spec)):
                raise HTTPException(400, '请指定完整来源 owner/repo:directory')
        elif action != 'sync':
            if current is None:
                raise HTTPException(404, '已安装的 Skill 不存在，请刷新列表')
            if not valid_skill_directory(current['directory']):
                raise HTTPException(409, '无法核对已安装的 Skill 目录')
            if action == 'update' and not current['source']:
                raise HTTPException(400, '本地 Skill 没有可更新的仓库来源')
        destinations = check_skill_targets(action, spec, before, current, roots)
        backup()
        output = run_skill_command(['skills', action] + (['--', spec] if spec else []))
        after = installed_skills(roots)
        changed = next((i for i in after if i['id'] == spec), None)
        if action == 'sync':
            verified = all(skill_verified(i, roots) for i in after)
        elif action == 'uninstall':
            verified = changed is None and all(skill_file_status(root, current['directory']) == 'absent'
                                               for root in (roots[0], *destinations.values()))
        elif action == 'install':
            source, directory = spec.split(':')
            installed = next((i for i in after if i['source'] == source and i['directory'] == directory), None)
            verified = installed and installed['enabled_codex'] and skill_verified(installed, roots)
        else:
            enabled = action == 'enable' if action != 'update' else current['enabled_codex']
            verified = (changed and changed['enabled_codex'] == enabled and changed['other_apps'] == current['other_apps']
                        and skill_verified(changed, roots))
        if not verified:
            raise HTTPException(409, {'stage': 'file_sync', 'error': 'CLI 已执行，但数据库或 Skills 文件与预期不符。请刷新列表并检查目录与服务权限。'})
        return {'ok': True, 'stage': 'verified', 'message': '已核对安装记录和 Codex Skills 文件状态', 'output': output}


def run_skill_command(args):
    try:
        code, output = run_cc(args)
    except HTTPException as error:
        raise HTTPException(error.status_code, {'stage': 'apply', 'error': error.detail}) from error
    if code:
        raise HTTPException(400, {'stage': 'apply', 'error': output or f'cc-switch 退出码 {code}'})
    return output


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
    if info.get('scope') != 'read_only' and not p.confirmed:
        raise HTTPException(400, '请确认操作')
    known = {f['name'] for f in info['fields']}
    if set(p.values) - known:
        raise HTTPException(400, '包含未知参数')
    args = list(p.path)
    for f in sorted(info['fields'], key=lambda f: not f.get('positional', False)):
        val = p.values.get(f['name'])
        if f['required'] and not val:
            raise HTTPException(400, {'field': f['name'], 'error': '缺少参数 ' + f['name']})
        if val is None or val is False or val == '':
            continue
        if not f['value']:
            if val is not True:
                raise HTTPException(400, {'field': f['name'], 'error': '开关参数格式错误'})
            args.append(f['name'])
        else:
            vals = val if isinstance(val, list) else [val]
            if any(not isinstance(v, str) or '\x00' in v or (f.get('positional') and v.startswith('-')) for v in vals):
                raise HTTPException(400, {'field': f['name'], 'error': '参数格式错误'})
            for v in vals:
                args.extend([v] if f.get('positional') else [f['name'], v])
    if app == 'codex' and p.path in (['skills', 'disable'], ['skills', 'uninstall']):
        if p.values.get('--apps'):
            apps = p.values['--apps']
            apps = apps if isinstance(apps, list) else [apps]
            if any(name.strip() != 'codex' for value in apps for name in value.split(',')):
                raise HTTPException(400, {'field': '--apps', 'error': '停用范围为 Codex，请核对 --apps'})
        positional = next((f['name'] for f in info['fields'] if f.get('positional')), None)
        if positional is None:
            raise HTTPException(400, '当前 cc-switch 未提供可核对的技能参数')
        for field in p.values:
            if field not in (positional, '--apps') and p.values[field]:
                raise HTTPException(400, {'field': field, 'error': '此参数不在已核对的执行范围内'})
        spec = p.values.get(positional)
        if isinstance(spec, list) and len(spec) == 1:
            spec = spec[0]
        if not isinstance(spec, str) or not spec.strip():
            raise HTTPException(400, {'field': positional, 'error': '请输入一个已安装技能的目录或 ID'})
        return apply_codex_skill_action(p.path[1], spec.strip(), positional)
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
