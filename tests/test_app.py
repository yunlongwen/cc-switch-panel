import json
import os
import sqlite3
import signal
import stat
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import pytest
import asyncio
import httpx
import socket
from contextlib import contextmanager

class ASGIClient:
    def request(self, method, path, **kwargs):
        async def send():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=panel.app), base_url="http://testserver") as c:
                return await c.request(method, path, **kwargs)
        return asyncio.run(send())
    def get(self, path, **kwargs): return self.request("GET", path, **kwargs)
    def post(self, path, **kwargs): return self.request("POST", path, **kwargs)
    def put(self, path, **kwargs): return self.request("PUT", path, **kwargs)
    def delete(self, path, **kwargs): return self.request("DELETE", path, **kwargs)
import app as panel


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(panel.connection_validation.socket, 'getaddrinfo', lambda host, port, **kwargs: [
        (socket.AF_INET, socket.SOCK_STREAM, 6, '', ('93.184.216.34', port))])
    path = tmp_path / 'state.db'
    con = sqlite3.connect(path)
    con.executescript('''
        CREATE TABLE providers(id TEXT,app_type TEXT,name TEXT,settings_config TEXT,
        website_url TEXT DEFAULT '',notes TEXT DEFAULT '',is_current INTEGER DEFAULT 0,
        in_failover_queue INTEGER DEFAULT 0,sort_index INTEGER,created_at INTEGER,
        PRIMARY KEY(id,app_type));
        CREATE TABLE mcp_servers(id TEXT PRIMARY KEY,name TEXT,server_config TEXT,description TEXT,
        enabled_claude INTEGER DEFAULT 0,enabled_codex INTEGER DEFAULT 0,
        enabled_gemini INTEGER DEFAULT 0,enabled_opencode INTEGER DEFAULT 0,
        enabled_hermes INTEGER DEFAULT 0,enabled_pi INTEGER DEFAULT 0);
        CREATE TABLE prompts(id TEXT,app_type TEXT,name TEXT,content TEXT,description TEXT,
        enabled INTEGER,created_at INTEGER,updated_at INTEGER,PRIMARY KEY(id,app_type));
        CREATE TABLE skills(id TEXT,name TEXT,directory TEXT,enabled_codex INTEGER);
    ''')
    for a in ['codex','claude']:
        con.execute('INSERT INTO providers(id,app_type,name,settings_config) VALUES(?,?,?,?)',
                    ('same',a,a,json.dumps({'auth':{'OPENAI_API_KEY':'original-secret'},'config':'model = "sample"'})))
    con.commit()
    con.close()
    monkeypatch.setattr(panel,'DB',str(path))
    monkeypatch.setattr(panel,'BACKUPS',tmp_path / 'backups')
    monkeypatch.setattr(panel,'CODEX_CONFIG',tmp_path / 'config.toml')
    monkeypatch.setattr(panel,'MODELS_JSON',tmp_path / 'models.json')
    monkeypatch.setattr(panel,'MODEL_OWNERSHIP',tmp_path / 'ownership.json')
    # This sandbox blocks cross-thread event-loop wakeups. Execute the ASGI
    # adapter's synchronous endpoints inline; database/CLI calls are unchanged.
    import anyio.to_thread
    async def inline(func, *args, **kwargs):
        return func(*args)
    monkeypatch.setattr(anyio.to_thread, 'run_sync', inline)
    return ASGIClient()


def test_agent_isolation_and_mask(client):
    assert client.get('/api/state?app=claude').json()['providers'][0]['name']=='claude'
    assert client.get('/api/state?app=invalid').status_code==400
    detail=client.get('/api/providers/same?app=codex').json()
    assert detail['config']['auth']['OPENAI_API_KEY']==panel.MASK
    assert 'original-secret' not in client.get('/api/state').text


def test_other_agent_delete_preserves_codex_models_with_same_provider_id(client):
    panel.models_file.merge_provider(panel.MODELS_JSON, panel.MODEL_OWNERSHIP, 'same', ['managed'])
    with patch.object(panel, 'run_pty', side_effect=delete_cli):
        response = client.delete('/api/providers/same?app=claude')
    assert response.status_code == 200
    assert [e['slug'] for e in json.loads(panel.MODELS_JSON.read_text())['models']] == ['managed']


def delete_cli(args, app, timeout):
    with panel.database(True) as con:
        con.execute('DELETE FROM providers WHERE app_type=? AND id=?', (app, args[-1]))
    return 0, 'deleted'


def test_delete_requires_provider_absence_before_cleaning_models(client):
    panel.models_file.merge_provider(panel.MODELS_JSON, panel.MODEL_OWNERSHIP, 'same', ['managed'])
    catalog = panel.MODELS_JSON.read_bytes()
    ownership = panel.MODEL_OWNERSHIP.read_bytes()
    with patch.object(panel, 'run_pty', return_value=(0, 'cancelled')):
        response = client.delete('/api/providers/same?app=codex')
    assert response.status_code == 409
    assert '仍存在' in response.json()['error']
    assert panel.MODELS_JSON.read_bytes() == catalog
    assert panel.MODEL_OWNERSHIP.read_bytes() == ownership


def test_signalled_pty_command_returns_signal_exit_code(tmp_path, monkeypatch):
    executable = tmp_path / 'test-cli'
    executable.write_text('#!/bin/sh\nkill -TERM "$$"\n')
    executable.chmod(0o700)
    monkeypatch.setattr(panel, 'CC', str(executable))
    code, _ = panel.run_pty(['provider', 'delete', 'same'])
    assert code == -signal.SIGTERM


def test_delete_reports_partial_cleanup_and_accepts_retry(client):
    panel.models_file.merge_provider(panel.MODELS_JSON, panel.MODEL_OWNERSHIP, 'same', ['managed'])
    original = panel.MODEL_OWNERSHIP.read_bytes()
    panel.MODEL_OWNERSHIP.write_text('invalid JSON')
    with patch.object(panel, 'run_pty', side_effect=delete_cli) as cli:
        response = client.delete('/api/providers/same?app=codex')
        assert response.status_code == 200
        assert '清理' in response.json()['message']
        assert panel.MODEL_OWNERSHIP.read_text() == 'invalid JSON'
        panel.MODEL_OWNERSHIP.write_bytes(original)
        assert client.delete('/api/providers/same?app=codex').status_code == 200
        assert cli.call_count == 1
    assert json.loads(panel.MODELS_JSON.read_text())['models'] == []


def test_push_models_requires_current_scoped_catalog(client):
    url = '/api/codex/providers/same/push-models'
    assert client.post(url).status_code == 400
    with panel.database(True) as con:
        panel.write_catalog(con, 'same', {'config': 'model_provider = "previous"'}, ['stale'], 1)
    assert client.post(url).status_code == 400
    assert not panel.MODELS_JSON.exists()
    with panel.database(True) as con:
        row = con.execute("SELECT settings_config FROM providers WHERE app_type='codex' AND id='same'").fetchone()
        panel.write_catalog(con, 'same', json.loads(row[0]), ['current'], 2)
    assert client.post(url + '?app=claude').status_code == 400
    assert client.post(url).json()['added'] == ['current']


@pytest.mark.parametrize('write', [False, True])
def test_database_never_creates_a_missing_user_database(tmp_path, monkeypatch, write):
    missing = tmp_path / 'not-created.db'
    monkeypatch.setattr(panel, 'DB', missing)

    with pytest.raises(panel.HTTPException) as error:
        with panel.database(write=write):
            pass

    assert error.value.status_code == 503
    assert not missing.exists()


def test_database_uri_supports_reserved_filename_characters(tmp_path, monkeypatch):
    target = tmp_path / 'state ?#; file.db'
    with sqlite3.connect(target) as connection:
        connection.execute('CREATE TABLE value (item TEXT)')
        connection.execute('INSERT INTO value VALUES (?)', ('preserved',))
    monkeypatch.setattr(panel, 'DB', target)

    with panel.database() as connection:
        assert connection.execute('SELECT item FROM value').fetchone()['item'] == 'preserved'


def test_malformed_existing_database_returns_redacted_service_error(client, tmp_path, monkeypatch):
    malformed = tmp_path / 'malformed.db'
    malformed.write_bytes(b'not a SQLite database')
    monkeypatch.setattr(panel, 'DB', malformed)

    response = client.get('/api/state')

    assert response.status_code == 503
    assert '现有 cc-switch 数据库' in response.json()['error']
    assert 'not a SQLite database' not in response.text


def test_state_endpoint_reports_missing_database_without_initializing_it(client, tmp_path, monkeypatch):
    missing = tmp_path / 'missing.db'
    monkeypatch.setattr(panel, 'DB', missing)

    response = client.get('/api/state')

    assert response.status_code == 503
    assert '现有 cc-switch 数据库' in response.json()['error']
    assert not missing.exists()


def test_write_origins_do_not_include_a_deployment_host_by_default(client, monkeypatch):
    monkeypatch.setattr(panel, 'PUBLIC_ORIGINS', frozenset())

    denied = client.post('/api/unconfigured-route', headers={'origin': 'https://published-host.example'})
    allowed = client.post('/api/unconfigured-route', headers={'origin': 'http://testserver'})

    assert denied.status_code == 403
    assert allowed.status_code == 404


def test_write_origin_scheme_must_match_effective_request_scheme(client, monkeypatch):
    monkeypatch.setattr(panel, 'PUBLIC_ORIGINS', frozenset())

    insecure = client.post('/api/unconfigured-route', headers={'origin': 'https://testserver'})
    same_origin = client.post('/api/unconfigured-route', headers={'origin': 'http://testserver'})

    assert insecure.status_code == 403
    assert same_origin.status_code == 404


def test_write_origins_can_be_configured_without_disabling_same_origin(client, monkeypatch):
    monkeypatch.setattr(panel, 'PUBLIC_ORIGINS', frozenset({'https://panel.example'}))

    configured = client.post('/api/unconfigured-route', headers={'origin': 'https://panel.example'})
    same_host = client.post('/api/unconfigured-route', headers={'origin': 'http://testserver'})

    assert configured.status_code == 404
    assert same_host.status_code == 404


def test_runtime_endpoint_is_a_public_startup_snapshot(client, tmp_path, monkeypatch):
    with patch.object(panel, 'database', side_effect=AssertionError('runtime must not read DB')), \
         patch.object(panel, 'run_cc', side_effect=AssertionError('runtime must not run CLI')):
        r = client.get('/api/runtime')
    assert r.status_code == 200
    data = r.json()
    assert set(data) == {'ok', 'api_version', 'version', 'build_id', 'capabilities'}
    assert data['ok'] and data['api_version'] == 1
    assert data['version'] is None or __import__('re').fullmatch(r'\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?', data['version'])
    assert data['build_id'] is None or __import__('re').fullmatch('[0-9a-f]{12}', data['build_id'])
    assert data['capabilities'] == {'codex': {
        'model_save': True, 'connection_metadata': True, 'connection_auth': True, 'file_readback': True, 'diagnostics': True,
        'connection_validation': True, 'mcp_management': True, 'skills_management': True}}
    assert r.headers['cache-control'] == 'no-store'
    original = data.copy()
    # Redirect the on-disk manifest without changing imported startup state.
    monkeypatch.setattr(panel, 'ROOT', tmp_path)
    (tmp_path / 'runtime-build.json').write_text('{"build_id":"ffffffffffff"}')
    assert client.get('/api/runtime').json() == original


def test_draft_model_discovery_and_probe_return_safe_real_results(client, monkeypatch):
    class FakeTransport:
        def request(self, method, url, headers, body, timeout, follow_redirects):
            if method == 'GET':
                return panel.connection_validation.HttpResponse(200, {}, b'{"data":[{"id":"real-model"}]}')
            return panel.connection_validation.HttpResponse(200, {}, b'{"id":"r","output":[]}')
    monkeypatch.setattr(panel.connection_validation, 'HttpTransport', FakeTransport)
    draft = {'name':'Draft','base_url':'https://api.example/v1','api_key':'secret-value','wire_api':'responses','model':'real-model'}
    models = client.post('/api/codex/connections/models', json=draft)
    assert models.status_code == 200 and models.json()['models'] == ['real-model']
    checked = client.post('/api/codex/connections/validate', json=draft)
    assert checked.status_code == 200 and checked.json()['ok'] is True
    assert checked.json()['receipt']
    assert 'secret-value' not in checked.text


def test_validated_draft_adds_without_switching_and_saves_catalog(client, monkeypatch):
    class FakeTransport:
        def request(self, method, url, headers, body, timeout, follow_redirects):
            if method == 'GET':
                return panel.connection_validation.HttpResponse(200, {}, b'{"data":[{"id":"catalog-model"}]}')
            return panel.connection_validation.HttpResponse(200, {}, b'{"id":"r","output":[]}')
    monkeypatch.setattr(panel.connection_validation, 'HttpTransport', FakeTransport)
    draft = {'name':'New API','base_url':'https://api.example/v1','api_key':'secret-value','wire_api':'responses','model':'model-a','models':['forged-model']}
    assert client.post('/api/codex/connections/models', json=draft).json()['models'] == ['catalog-model']
    checked = client.post('/api/codex/connections/validate', json=draft).json()
    response = client.post('/api/codex/connections', json={**draft, 'receipt':checked['receipt']})
    assert response.status_code == 200, response.text
    data = response.json()
    assert data['created'] and data['catalog_saved'] and data['id']
    with panel.database() as con:
        row = con.execute("SELECT * FROM providers WHERE app_type='codex' AND id=?", (data['id'],)).fetchone()
        catalog = con.execute("SELECT models FROM panel_model_catalog WHERE app_type='codex' AND provider_id=?", (data['id'],)).fetchone()
        assert row and row['is_current'] == 0 and catalog['models'] == '["model-a", "catalog-model"]'
        assert 'forged-model' not in catalog['models']
        assert json.loads(row['settings_config'])['auth']['OPENAI_API_KEY'] == 'secret-value'
    assert client.post('/api/codex/connections', json={**draft, 'receipt':checked['receipt']}).status_code == 409


def test_invalid_draft_and_unvalidated_create_do_not_call_network_or_insert(client, monkeypatch):
    def fail(*args, **kwargs):
        raise AssertionError('unsafe inputs must be rejected before network')
    monkeypatch.setattr(panel.connection_validation, 'probe_model', fail)
    bad = {'name':'New API','base_url':'https://user:secret@example.com/v1','api_key':'secret','wire_api':'responses','model':'m'}
    assert client.post('/api/codex/connections/validate', json=bad).status_code == 400
    assert client.post('/api/codex/connections', json={**bad, 'base_url':'https://api.example/v1'}).status_code == 409
    with panel.database() as con:
        assert con.execute("SELECT count(*) FROM providers WHERE app_type='codex'").fetchone()[0] == 1


def test_failed_insert_keeps_validation_receipt_for_retry(client, monkeypatch):
    class FakeTransport:
        def request(self, method, url, headers, body, timeout, follow_redirects):
            return panel.connection_validation.HttpResponse(200, {}, b'{"id":"r","output":[]}')
    monkeypatch.setattr(panel.connection_validation, 'HttpTransport', FakeTransport)
    draft = {'name':'Retry API','base_url':'https://api.example/v1','api_key':'key','wire_api':'responses','model':'m'}
    receipt = client.post('/api/codex/connections/validate', json=draft).json()['receipt']
    original = panel.database
    failed = [False]

    @contextmanager
    def fail_first_write(write=False):
        if write and not failed[0]:
            failed[0] = True
            raise sqlite3.OperationalError('temporary write failure')
        with original(write) as con:
            yield con

    monkeypatch.setattr(panel, 'database', fail_first_write)
    first = client.post('/api/codex/connections', json={**draft, 'receipt':receipt})
    assert first.status_code == 500
    second = client.post('/api/codex/connections', json={**draft, 'receipt':receipt})
    assert second.status_code == 200 and second.json()['created']


def test_in_place_edit_retains_secret_and_other_agent(client):
    r=client.put('/api/providers/same?app=codex',json={'name':'Updated','config':{'auth':{'OPENAI_API_KEY':panel.MASK},'config':'model = "new"'}})
    assert r.status_code==200,r.text
    with panel.database() as con:
        rows=con.execute('SELECT * FROM providers ORDER BY app_type').fetchall()
        assert rows[0]['name']=='claude'
        assert rows[1]['name']=='Updated'
        assert json.loads(rows[1]['settings_config'])['auth']['OPENAI_API_KEY']=='original-secret'
    assert len(list(panel.BACKUPS.glob('*.db')))==1
    assert stat.S_IMODE(panel.BACKUPS.stat().st_mode) == 0o700
    assert stat.S_IMODE(next(panel.BACKUPS.glob('*.db')).stat().st_mode) == 0o600


def test_backup_refuses_existing_directory_with_broad_permissions(client, tmp_path, monkeypatch):
    unsafe = tmp_path / 'shared-backups'
    unsafe.mkdir()
    unsafe.chmod(0o777)
    monkeypatch.setattr(panel, 'BACKUPS', unsafe)

    with pytest.raises(panel.HTTPException) as error:
        panel.backup()

    assert error.value.status_code == 503
    assert stat.S_IMODE(unsafe.stat().st_mode) == 0o777
    assert list(unsafe.iterdir()) == []


def test_first_save_creates_missing_private_backup_parents(client, tmp_path, monkeypatch):
    state = tmp_path / 'state'
    directory = state / 'ccswitch-panel' / 'backups'
    monkeypatch.setattr(panel, 'BACKUPS', directory)
    response = client.put('/api/codex/providers/same/model', json=codex_payload(client, model='updated'))
    assert response.status_code == 200
    for path in (state, directory.parent, directory):
        assert stat.S_IMODE(path.stat().st_mode) == 0o700
    [snapshot] = directory.glob('*.db')
    with sqlite3.connect(snapshot) as con:
        raw = con.execute("SELECT settings_config FROM providers WHERE app_type='codex'").fetchone()[0]
    assert panel.codex_fields(json.loads(raw))['model'] == 'sample'


def test_missing_backup_parent_under_untrusted_ancestor_is_not_created(client, tmp_path, monkeypatch):
    shared = tmp_path / 'shared'
    shared.mkdir()
    shared.chmod(0o777)
    monkeypatch.setattr(panel, 'BACKUPS', shared / 'missing' / 'backups')
    with pytest.raises(panel.HTTPException) as error:
        panel.backup()
    assert error.value.status_code == 503
    assert not (shared / 'missing').exists()


def test_backup_refuses_nonsticky_writable_ancestor(client, tmp_path, monkeypatch):
    shared = tmp_path / 'shared'
    shared.mkdir()
    shared.chmod(0o777)
    unsafe = shared / 'backups'
    unsafe.mkdir(mode=0o700)
    unsafe.chmod(0o700)
    monkeypatch.setattr(panel, 'BACKUPS', unsafe)

    with pytest.raises(panel.HTTPException) as error:
        panel.backup()

    assert error.value.status_code == 503
    assert list(unsafe.iterdir()) == []


def test_backup_refuses_symlinked_path_component(client, tmp_path, monkeypatch):
    real_parent = tmp_path / 'real-parent'
    real_parent.mkdir()
    alias = tmp_path / 'backup-alias'
    alias.symlink_to(real_parent, target_is_directory=True)
    target = alias / 'backups'
    monkeypatch.setattr(panel, 'BACKUPS', target)

    with pytest.raises(panel.HTTPException) as error:
        panel.backup()

    assert error.value.status_code == 503
    assert not (real_parent / 'backups').exists()


@pytest.mark.parametrize('ancestor_mode', [0o1777, 0o755, 0o700])
def test_backup_refuses_foreign_owned_writable_ancestor(client, tmp_path, monkeypatch, ancestor_mode):
    foreign = tmp_path / 'foreign-writable'
    foreign.mkdir()
    foreign.chmod(ancestor_mode)
    unsafe = foreign / 'backups'
    unsafe.mkdir(mode=0o700)
    unsafe.chmod(0o700)
    monkeypatch.setattr(panel, 'BACKUPS', unsafe)
    original_stat = Path.stat

    def foreign_owner(path, *args, **kwargs):
        metadata = original_stat(path, *args, **kwargs)
        if path == foreign:
            return SimpleNamespace(st_mode=metadata.st_mode, st_uid=os.getuid() + 1)
        return metadata

    monkeypatch.setattr(Path, 'stat', foreign_owner)

    with pytest.raises(panel.HTTPException) as error:
        panel.backup()

    assert error.value.status_code == 503
    assert list(unsafe.iterdir()) == []


def test_current_provider_apply_failure_is_explicit(client):
    with panel.database(True) as con:
        con.execute("UPDATE providers SET is_current=1 WHERE app_type='codex'")
    with patch.object(panel,'run_cc',return_value=(1,'apply failed')):
        r=client.put('/api/providers/same',json={'name':'Saved','config':{}})
    assert r.status_code==409
    assert '已保存' in r.json()['error']


def test_cross_site_write_rejected(client):
    r=client.delete('/api/providers/same',headers={'Origin':'https://another.example'})
    assert r.status_code==403


def test_mcp_edit_and_secret_preservation(client):
    with patch.object(panel,'run_cc',return_value=(0,'synced')):
        p={'id':'tool','name':'Tool','config':{'command':'node','env':{'API_TOKEN':'secret'}},'apps':['codex','claude']}
        assert client.put('/api/resources/mcp',json=p).status_code==200
        r=client.get('/api/resources/mcp').json()['items'][0]
        assert r['server_config']['env']['API_TOKEN']==panel.MASK
        p['config']=r['server_config'];p['apps']=['claude']
        assert client.put('/api/resources/mcp',json=p).status_code==200
    with panel.database() as con:
        r=con.execute('select * from mcp_servers').fetchone()
        assert not r['enabled_codex'] and r['enabled_claude']
        assert json.loads(r['server_config'])['env']['API_TOKEN']=='secret'


def test_prompt_create_and_update(client):
    p={'id':'review','name':'Review','content':'Review this code.'}
    assert client.put('/api/resources/prompts?app=claude',json=p).status_code==200
    assert client.get('/api/resources/prompts?app=codex').json()['items']==[]
    p['content']='Updated'
    assert client.put('/api/resources/prompts?app=claude',json=p).status_code==200
    assert client.get('/api/resources/prompts?app=claude').json()['items'][0]['content']=='Updated'


@pytest.mark.skipif(not Path(panel.CC).is_file(), reason='cc-switch binary is not installed')
def test_command_help_from_real_binary(client):
    r=client.get('/api/commands?path=provider/add').json()
    assert r['ok']
    assert any(f['name']=='--config' and f['value'] for f in r['fields'])
    assert client.get('/api/commands?path=provider/edit').json()['interactive']


def test_workbench_groups_follow_the_installed_cli(client, request):
    responses = {
        ('--help',): 'Commands:\n  skills  Manage skills\n  update  Update binary\n  help  Print help',
        ('skills', '--help'): 'Commands:\n  list  List installed skills',
    }
    panel.command_help.cache_clear()
    request.addfinalizer(panel.command_help.cache_clear)
    with patch.object(panel, 'run_cc', side_effect=lambda args, **kw: (0, responses[tuple(args)])):
        root = client.get('/api/commands').json()
        assert root['commands'] == [{'name': 'skills', 'description': 'Manage skills'}]
        nested = client.get('/api/commands?path=skills').json()
        assert nested['groups'] == ['skills']
        assert nested['commands'][0]['name'] == 'list'
        assert client.get('/api/commands?path=proxy').status_code == 400


def test_command_validation_and_literal_arguments(client, request):
    responses = {
        ('provider', '--help'): 'Commands:\n  add  Add provider\n  edit  Edit provider',
        ('provider', 'add', '--help'): 'Options:\n  --name <NAME>  Name\n  --api-key <KEY>  API key',
        ('provider', 'edit', '--help'): 'Options:\n  --help  Print help',
    }
    panel.command_help.cache_clear()
    request.addfinalizer(panel.command_help.cache_clear)
    with patch.object(panel, 'run_cc', side_effect=lambda args, **kwargs: (0, responses[tuple(args)])):
        for args in responses:
            panel.command_help(args[:-1])
    with patch.object(panel,'run_cc',return_value=(0,'done')) as run:
        payload={'path':['provider','add'],'values':{'--name':'$(touch /tmp/never)','--api-key':'secret'},'confirmed':True}
        assert client.post('/api/commands',json=payload).status_code==200
        assert '$(touch /tmp/never)' in run.call_args.args[0]
        payload['values']['--invalid']='x'
        assert client.post('/api/commands',json=payload).status_code==400
        assert client.post('/api/commands',json={'path':['provider','not-real'],'confirmed':True}).status_code==400
        assert client.post('/api/commands',json={'path':['provider','edit'],'confirmed':True}).status_code==400


def test_workbench_write_requires_confirmation_before_cli(client, monkeypatch):
    def fake_help(path):
        if path == ('provider',):
            return {'ok': True, 'commands': [{'name': 'switch'}], 'fields': [], 'interactive': False}
        return {'ok': True, 'commands': [], 'interactive': False, 'scope': 'agent',
                'scope_summary': '仅影响当前 Agent',
                'fields': [{'name': '<ID>', 'value': True, 'required': True, 'positional': True}]}
    monkeypatch.setattr(panel, 'command_help', fake_help)
    calls = []
    monkeypatch.setattr(panel, 'cli', lambda args, selected='codex': calls.append(args) or {'ok': True, 'output': ''})
    payload = {'path': ['provider', 'switch'], 'values': {'<ID>': 'demo'}}
    assert client.post('/api/commands', json=payload).status_code == 400
    assert calls == []
    assert client.post('/api/commands', json={**payload, 'confirmed': True}).status_code == 200
    assert calls == [['provider', 'switch', 'demo']]


def test_workbench_read_only_command_does_not_require_confirmation(client, monkeypatch):
    def fake_help(path):
        if path == ('provider',):
            return {'ok': True, 'commands': [{'name': 'list'}], 'fields': [], 'interactive': False}
        return {'ok': True, 'commands': [], 'fields': [], 'interactive': False,
                'scope': 'read_only', 'scope_summary': '只读查询，不会修改配置'}
    monkeypatch.setattr(panel, 'command_help', fake_help)
    calls = []
    monkeypatch.setattr(panel, 'cli', lambda args, selected='codex': calls.append(args) or {'ok': True, 'output': ''})
    assert client.post('/api/commands', json={'path': ['provider', 'list']}).status_code == 200
    assert calls == [['provider', 'list']]


def test_assets_and_headers(client):
    r=client.get('/')
    assert r.status_code==200 and 'Agent 工作空间' in r.text
    assert r.headers['cache-control']=='no-store'
    assert client.get('/static/app.js').status_code==200
    assert client.get('/static/app.css').status_code==200


def test_native_agent_database_names(client):
    with panel.database(True) as con:
        for key in ['opencode','openclaw']:
            con.execute('INSERT INTO providers(id,app_type,name,settings_config) VALUES(?,?,?,?)',('native',key,key,'{}'))
    for selected in ['open-code','open-claw']:
        r=client.get('/api/state?app='+selected).json()
        assert len(r['providers'])==1
        assert next(a for a in r['agents'] if a['id']==selected)['count']==1
        assert client.get('/api/providers/native?app='+selected).status_code==200
        assert client.put('/api/providers/native?app='+selected,json={'name':'Native','config':{}}).status_code==200


def test_invalid_toml_does_not_write(client):
    r=client.put('/api/providers/same',json={'name':'Invalid','config':{'config':'model = "unterminated'}})
    assert r.status_code==400
    assert client.get('/api/providers/same').json()['name']=='codex'
    r=client.post('/api/providers',json={'name':'   '})
    assert r.status_code==400


def test_mcp_syncs_agents_removed_from_matrix(client):
    p={'id':'shared','name':'Shared','config':{'command':'node'},'apps':['codex','claude']}
    with patch.object(panel,'run_cc',return_value=(0,'ok')) as run:
        assert client.put('/api/resources/mcp',json=p).status_code==200
        assert {call.args[1] for call in run.call_args_list}=={'codex','claude'}
        run.reset_mock()
        p['apps']=[]
        assert client.put('/api/resources/mcp',json=p).status_code==200
        assert {call.args[1] for call in run.call_args_list}=={'codex','claude'}


def test_mcp_partial_sync_failure_is_reported(client):
    p={'id':'shared','name':'Shared','config':{'command':'node'},'apps':['codex','claude']}
    with patch.object(panel,'run_cc',return_value=(1,'sync error')) as run:
        r=client.put('/api/resources/mcp',json=p)
    assert r.status_code==409 and run.call_count==2
    assert client.get('/api/resources/mcp').json()['items'][0]['id']=='shared'


def test_background_login_status_and_cancel(client):
    panel.JOBS.clear()
    with patch.object(panel.threading,'Thread'):
        assert client.post('/api/auth/login?app=claude',json={}).status_code==400
        r=client.post('/api/auth/login',json={})
        assert r.status_code==200
        key=r.json()['job_id']
        assert client.get('/api/jobs/'+key).json()['status']=='running'
        assert client.post('/api/auth/login',json={}).status_code==409
        assert client.post('/api/jobs/'+key+'/cancel',json={}).status_code==200
        assert panel.JOBS[key]['cancelled']
    panel.JOBS.clear()
    assert client.get('/api/jobs/missing').status_code==404


def codex_payload(client, **changes):
    detail=client.get('/api/codex/providers/same/model').json()
    return {**detail['fields'], 'revision':detail['revision'], **changes}


def test_codex_diagnostics_is_read_only(client):
    with panel.database(True) as con:
        con.execute("UPDATE providers SET is_current=1 WHERE app_type='codex'")
    panel.CODEX_CONFIG.write_text('model="sample"')
    before = client.get('/api/providers/same').json()
    with patch.object(panel, 'backup', side_effect=AssertionError('read only')), \
         patch.object(panel, 'run_cc', side_effect=AssertionError('no CLI')):
        response = client.get('/api/codex/providers/same/diagnostics')
    assert response.status_code == 200
    result = response.json()
    assert result['id'] == 'same' and result['is_current'] is True
    assert result['status'] == 'matched' and result['checked_at'] > 0
    assert result['session_status'] == 'unverified'
    assert 'original-secret' not in response.text
    assert client.get('/api/providers/same').json() == before
    assert client.get('/api/codex/providers/missing/diagnostics').status_code == 404


def test_codex_diagnostics_detects_concurrent_change(client):
    panel.CODEX_CONFIG.write_text('model="sample"')
    original = panel.CODEX_CONFIG.read_text
    def changed(*args, **kwargs):
        with panel.database(True) as con:
            con.execute("UPDATE providers SET name='external-edit' WHERE app_type='codex'")
        return original(*args, **kwargs)
    with patch.object(type(panel.CODEX_CONFIG), 'read_text', side_effect=changed):
        response = client.get('/api/codex/providers/same/diagnostics')
    assert response.status_code == 409
    assert '已变化' in response.json()['error']


def test_codex_visual_model_edit_preserves_unrelated_config(client):
    import tomllib
    original='''# original header
model = "old"
model_provider = "custom"
# Keep this note
[model_providers.custom]
name = "My provider"
base_url = "https://old.invalid/v1"
wire_api = "responses"
experimental_bearer_token = "toml-secret"
[tui]
notifications = true
[features]
custom = true
'''
    with panel.database(True) as con:
        con.execute("UPDATE providers SET settings_config=? WHERE app_type='codex'",(json.dumps({'auth':{'OPENAI_API_KEY':'original-secret'},'config':original,'extra':{'keep':True}}),))
    detail=client.get('/api/codex/providers/same/model').json()
    assert detail['fields']['has_key'] and len(detail['revision'])==64
    assert 'toml-secret' not in json.dumps(detail)
    payload=codex_payload(client,model='new-model',reasoning_effort='high',verbosity='low',base_url='https://new.invalid/v1',wire_api='responses')
    r=client.put('/api/codex/providers/same/model',json=payload)
    assert r.status_code==200,r.text
    with panel.database() as con:
        cfg=json.loads(con.execute("SELECT settings_config FROM providers WHERE app_type='codex'").fetchone()[0])
    parsed=tomllib.loads(cfg['config'])
    assert parsed['model']=='new-model'
    assert parsed['model_reasoning_effort']=='high'
    assert parsed['model_verbosity']=='low'
    assert parsed['model_providers']['custom']['base_url']=='https://new.invalid/v1'
    assert parsed['model_providers']['custom']['experimental_bearer_token']=='toml-secret'
    assert parsed['tui']=={'notifications':True}
    assert parsed['features']=={'custom':True}
    assert cfg['extra']=={'keep':True}
    assert '# Keep this note' in cfg['config']
    assert cfg['auth']['OPENAI_API_KEY']=='original-secret'


def test_codex_revision_conflict_and_invalid_endpoint(client):
    payload=codex_payload(client,model='new')
    assert client.put('/api/codex/providers/same/model',json=payload).status_code==200
    assert client.put('/api/codex/providers/same/model',json=payload).status_code==409
    for endpoint in ['file:///etc/passwd','https://user:password@example.com','https://[invalid']:
        data=codex_payload(client,model='new',base_url=endpoint)
        assert client.put('/api/codex/providers/same/model',json=data).status_code==400


def test_codex_connection_metadata_is_saved_with_model_form(client):
    detail = client.get('/api/codex/providers/same/model').json()
    assert detail.get('connection_metadata') is True
    assert detail['notes'] == '' and detail['website_url'] == ''
    payload = codex_payload(client, name='  Renamed connection  ', notes='New note',
                            website_url='https://provider.invalid', base_url='https://api.invalid/v1')
    r = client.put('/api/codex/providers/same/model', json=payload)
    assert r.status_code == 200, r.text
    saved = client.get('/api/providers/same').json()
    assert saved['name'] == 'Renamed connection'
    assert saved['website_url'] == 'https://provider.invalid'
    assert saved['notes'] == 'New note'
    assert client.get('/api/state').json()['providers'][0]['name'] == 'Renamed connection'
    assert client.get('/api/providers/same?app=claude').json()['name'] == 'claude'
    with panel.database() as con:
        cfg = json.loads(con.execute("SELECT settings_config FROM providers WHERE app_type='codex'").fetchone()[0])
    assert cfg['auth']['OPENAI_API_KEY'] == 'original-secret'
    # Older callers omitting metadata must preserve it.
    r = client.put('/api/codex/providers/same/model', json=codex_payload(client, model='next'))
    assert r.status_code == 200
    saved = client.get('/api/providers/same').json()
    assert (saved['name'], saved['website_url'], saved['notes']) == (
        'Renamed connection', 'https://provider.invalid', 'New note')
    # Empty optional metadata can be explicitly cleared.
    r = client.put('/api/codex/providers/same/model', json=codex_payload(client, notes='', website_url=''))
    assert r.status_code == 200
    saved = client.get('/api/providers/same').json()
    assert saved['notes'] == saved['website_url'] == ''


def test_codex_connection_metadata_participates_in_revision(client):
    payload = codex_payload(client, name='My edit')
    with panel.database(True) as con:
        con.execute("UPDATE providers SET name='Another edit' WHERE app_type='codex'")
    r = client.put('/api/codex/providers/same/model', json=payload)
    assert r.status_code == 409
    assert client.get('/api/providers/same').json()['name'] == 'Another edit'


@pytest.mark.parametrize('changes', [{'name': '  '}, {'name': 'x' * 151},
                                     {'website_url': 'javascript:alert(1)'}])
def test_codex_invalid_connection_metadata_does_not_save(client, changes):
    before = client.get('/api/providers/same').json()
    r = client.put('/api/codex/providers/same/model', json=codex_payload(client, **changes))
    assert r.status_code in (400, 422)
    assert client.get('/api/providers/same').json() == before


def test_codex_model_activate_and_key_update(client):
    payload=codex_payload(client,model='selected-model',base_url='https://example.invalid/v1',wire_api='responses',api_key='replacement',activate=True)
    def apply(args, selected):
        with panel.database() as con:
            cfg=json.loads(con.execute("SELECT settings_config FROM providers WHERE app_type='codex'").fetchone()[0])
        panel.CODEX_CONFIG.write_text(cfg['config'])
        return 0,'applied'
    with patch.object(panel,'run_cc',side_effect=apply) as run:
        r=client.put('/api/codex/providers/same/model',json=payload)
    assert r.status_code==200 and r.json()['applied']
    assert run.call_args.args==(['use','same'],'codex')
    with panel.database() as con:
        cfg=json.loads(con.execute("SELECT settings_config FROM providers WHERE app_type='codex'").fetchone()[0])
    import tomllib
    assert cfg['auth']['OPENAI_API_KEY']=='replacement'
    parsed=tomllib.loads(cfg['config'])
    assert parsed['model_provider']=='custom'
    assert parsed['model_providers']['custom']['requires_openai_auth'] is True


def test_toml_patcher_multiline_and_dotted_keys():
    import tomllib
    source='''# header
model = "old"
note = """keep
[not.a.real.table]
model = 'inside-string'
"""
model_providers.custom.base_url = "https://old.invalid"
[other]
model = "leave-me"
'''
    result=panel.patch_toml(source,(),'model','quote"model')
    result=panel.patch_toml(result,('model_providers','custom'),'base_url','https://new.invalid')
    parsed=tomllib.loads(result)
    assert parsed['model']=='quote"model'
    assert parsed['other']['model']=='leave-me'
    assert "model = 'inside-string'" in parsed['note']
    assert parsed['model_providers']['custom']['base_url']=='https://new.invalid'


def test_codex_live_state_and_remote_models(client):
    panel.CODEX_CONFIG.write_text('model="file-model"\nmodel_reasoning_effort="medium"\n')
    live=client.get('/api/state').json()['live']
    assert live['available'] and live['model']=='file-model'
    output='│ 1 ┆ model-a │\n│ 2 ┆ model-b │\n│ 3 ┆ model-a │'
    with patch.object(panel,'run_cc',return_value=(0,output)):
        r=client.post('/api/codex/providers/same/models',json={})
    assert r.json()['models']==['model-a','model-b']
    assert client.get('/api/codex/providers/missing/model').status_code==404


def test_synced_catalog_survives_reload_without_changing_configuration(client):
    before = client.get('/api/providers/same').json()
    with patch.object(panel, 'run_cc', return_value=(0, '│ 1 ┆ model-a │\n│ 2 ┆ model-b │')):
        response = client.post('/api/codex/providers/same/models').json()
    assert response.get('saved') is True
    detail = client.get('/api/codex/providers/same/model').json()
    assert detail['catalog']['models'] == ['model-a', 'model-b']
    assert detail['catalog']['updated_at'] > 0
    assert client.get('/api/providers/same').json() == before
    # A selected model change must not discard the provider's synced directory.
    assert client.put('/api/codex/providers/same/model', json=codex_payload(client, model='model-b')).status_code == 200
    assert client.get('/api/codex/providers/same/model').json()['catalog']['models'] == ['model-a', 'model-b']
    assert client.get('/api/providers/same?app=claude').json()['name'] == 'claude'
    with panel.database() as con:
        cfg = json.loads(con.execute("SELECT settings_config FROM providers WHERE app_type='codex'").fetchone()[0])
    assert cfg['auth']['OPENAI_API_KEY'] == 'original-secret'


@pytest.mark.parametrize('connection_changes', [{'base_url': 'https://different.invalid/v1'},
                                               {'api_key': 'different-account-key'}])
def test_catalog_failure_or_empty_response_preserves_last_sync(client, connection_changes):
    with patch.object(panel, 'run_cc', return_value=(0, '│ 1 ┆ preserved-model │')):
        assert client.post('/api/codex/providers/same/models').status_code == 200
    for code, output in [(1, 'HTTP 530'), (0, 'no recognized model table')]:
        with patch.object(panel, 'run_cc', return_value=(code, output)):
            response = client.post('/api/codex/providers/same/models')
        assert response.status_code == (400 if code else 200)
        assert client.get('/api/codex/providers/same/model').json()['catalog']['models'] == ['preserved-model']
    # Address/credential changes must not reuse another account's cached catalog.
    payload = codex_payload(client, **connection_changes)
    assert client.put('/api/codex/providers/same/model', json=payload).status_code == 200
    assert client.get('/api/codex/providers/same/model').json()['catalog'] is None


def test_saved_model_catalog_is_isolated_by_provider(client):
    with patch.object(panel, 'run_cc', return_value=(0, '│ 1 ┆ first-provider-model │')):
        assert client.post('/api/codex/providers/same/models').status_code == 200
    with panel.database(True) as con:
        row = con.execute("SELECT settings_config FROM providers WHERE app_type='codex'").fetchone()
        con.execute("INSERT INTO providers(id,app_type,name,settings_config) VALUES('second','codex','Second',?)", (row[0],))
    assert client.get('/api/codex/providers/second/model').json()['catalog'] is None
    with patch.object(panel, 'run_cc', return_value=(0, '│ 1 ┆ second-provider-model │')):
        assert client.post('/api/codex/providers/second/models').status_code == 200
    assert client.get('/api/codex/providers/same/model').json()['catalog']['models'] == ['first-provider-model']
    assert client.get('/api/codex/providers/second/model').json()['catalog']['models'] == ['second-provider-model']


def test_catalog_sync_rejects_connection_changed_during_fetch(client):
    def fetch(*args, **kwargs):
        with panel.database(True) as con:
            con.execute("UPDATE providers SET settings_config=? WHERE app_type='codex'", (
                json.dumps({'config': 'model="sample"', 'auth': {'OPENAI_API_KEY': 'new-account'}}),))
        return 0, '│ 1 ┆ old-account-model │'
    with patch.object(panel, 'run_cc', side_effect=fetch):
        r = client.post('/api/codex/providers/same/models')
    assert r.status_code == 409
    assert client.get('/api/codex/providers/same/model').json()['catalog'] is None


def test_codex_save_apply_failure_is_explicit(client):
    payload=codex_payload(client,model='saved-model',activate=True)
    with patch.object(panel,'run_cc',return_value=(1,'cannot apply')):
        r=client.put('/api/codex/providers/same/model',json=payload)
    assert r.status_code==409 and '已保存' in r.json()['error']
    assert r.json()['saved'] is True and r.json()['applied'] is False
    assert r.json()['stage'] == 'apply'
    assert client.get('/api/codex/providers/same/model').json()['fields']['model']=='saved-model'


@pytest.mark.parametrize('cli_result,stage', [((1, 'private CLI detail'), 'apply'), ((0, ''), 'file_sync')])
def test_codex_partial_save_retries_only_the_committed_revision(client, cli_result, stage):
    model_url = '/api/codex/providers/same/model'
    payload = codex_payload(client, model='saved-model', api_key='replacement-secret', activate=True)
    with patch.object(panel, 'run_cc', return_value=cli_result):
        partial = client.put(model_url, json=payload)
    revision = client.get(model_url).json()['revision']
    assert partial.status_code == 409
    assert partial.json().get('revision') == revision != payload['revision']
    assert partial.json()['stage'] == stage
    retry_url = f'/api/providers/same/switch?app=codex&revision={revision}'
    with patch.object(panel, 'backup', side_effect=AssertionError('retry must not save again')), \
         patch.object(panel, 'run_cc', return_value=cli_result):
        retry = client.post(retry_url)
    assert retry.status_code == 409
    assert retry.json()['revision'] == revision and retry.json()['stage'] == stage
    assert 'replacement-secret' not in retry.text and 'private CLI detail' not in retry.text
    with panel.database() as con:
        raw = con.execute("SELECT settings_config FROM providers WHERE app_type='codex' AND id='same'").fetchone()[0]
    cfg = json.loads(raw)
    assert cfg['auth']['OPENAI_API_KEY'] == 'replacement-secret'
    panel.CODEX_CONFIG.write_text(cfg['config'])
    with patch.object(panel, 'backup', side_effect=AssertionError('retry must not save again')), \
         patch.object(panel, 'run_cc', return_value=(0, '')) as command:
        retry = client.post(retry_url)
    assert retry.status_code == 200
    command.assert_called_once()
    assert retry.json()['applied'] and retry.json()['stage'] == 'verified'
    assert retry.json()['revision'] == revision and retry.json()['live']['model'] == 'saved-model'
    assert client.get(model_url).json()['revision'] == revision


def test_codex_retry_rejects_revision_changed_after_commit(client):
    payload = codex_payload(client, model='saved-model', activate=True)
    with patch.object(panel, 'run_cc', return_value=(1, 'failed')):
        client.put('/api/codex/providers/same/model', json=payload)
    revision = client.get('/api/codex/providers/same/model').json()['revision']
    with panel.database(True) as con:
        con.execute("UPDATE providers SET notes='external edit' WHERE app_type='codex'")
    with patch.object(panel, 'run_cc', return_value=(0, '')) as command:
        retry = client.post(f'/api/providers/same/switch?revision={revision}')
    assert retry.status_code == 409
    assert retry.json().get('saved') is not True
    command.assert_not_called()


def test_codex_saved_revision_survives_cli_json_formatting_but_detects_key_changes(client):
    url = '/api/codex/providers/same/model'
    payload = codex_payload(client, model='saved-model', activate=True)

    def compact_saved_json(*args):
        with panel.database(True) as con:
            row = con.execute("SELECT settings_config FROM providers WHERE app_type='codex'").fetchone()
            cfg = json.loads(row[0])
            con.execute("UPDATE providers SET settings_config=? WHERE app_type='codex'",
                        (json.dumps(cfg, sort_keys=True, separators=(',', ':')),))
            panel.CODEX_CONFIG.write_text(cfg['config'])
        return 1, ''

    with patch.object(panel, 'run_cc', side_effect=compact_saved_json):
        receipt = client.put(url, json=payload).json()
    retry_url = '/api/providers/same/switch?revision=' + receipt['revision']
    with patch.object(panel, 'run_cc', return_value=(0, '')):
        assert client.post(retry_url).status_code == 200

    with panel.database(True) as con:
        row = con.execute("SELECT settings_config FROM providers WHERE app_type='codex'").fetchone()
        cfg = json.loads(row[0])
        cfg['auth']['OPENAI_API_KEY'] = 'changed'
        con.execute("UPDATE providers SET settings_config=? WHERE app_type='codex'", (json.dumps(cfg),))
    with patch.object(panel, 'run_cc', return_value=(0, '')) as command:
        assert client.post(retry_url).status_code == 409
    command.assert_not_called()


def test_codex_partial_receipt_is_from_the_save_transaction(client):
    model_url = '/api/codex/providers/same/model'
    payload = codex_payload(client, model='saved-model', activate=True)
    saved_revisions = []

    def external_edit(*args):
        with panel.database(True) as con:
            row = con.execute("SELECT * FROM providers WHERE app_type='codex'").fetchone()
            saved_revisions.append(panel.codex_connection_revision(row))
            con.execute("UPDATE providers SET notes='concurrent edit' WHERE app_type='codex'")
        return 1, ''

    with patch.object(panel, 'run_cc', side_effect=external_edit):
        partial = client.put(model_url, json=payload)
    assert partial.status_code == 409
    assert partial.json().get('revision') == saved_revisions[0] != client.get(model_url).json()['revision']


def test_codex_retry_detects_an_external_edit_during_cli(client):
    revision = client.get('/api/codex/providers/same/model').json()['revision']
    panel.CODEX_CONFIG.write_text('model="sample"')

    def external_edit(*args):
        with panel.database(True) as con:
            con.execute("UPDATE providers SET notes='concurrent edit' WHERE app_type='codex'")
        return 0, ''

    with patch.object(panel, 'run_cc', side_effect=external_edit):
        retry = client.post(f'/api/providers/same/switch?revision={revision}')
    assert retry.status_code == 409
    assert retry.json().get('applied') is not True


def test_initial_apply_detects_an_external_edit_during_cli(client):
    url = '/api/codex/providers/same/model'
    payload = codex_payload(client, model='saved-model', activate=True)

    def concurrent_edit(*args):
        with panel.database(True) as con:
            raw = con.execute("SELECT settings_config FROM providers WHERE app_type='codex'").fetchone()[0]
            panel.CODEX_CONFIG.write_text(json.loads(raw)['config'])
            con.execute("UPDATE providers SET notes='external edit' WHERE app_type='codex'")
        return 0, ''

    with patch.object(panel, 'run_cc', side_effect=concurrent_edit):
        response = client.put(url, json=payload)
    assert response.status_code == 409
    assert response.json().get('applied') is not True
    assert '重新加载' in response.json()['error']
    assert client.get(url).json()['notes'] == 'external edit'


def test_codex_cli_success_but_skipped_live_sync_is_not_claimed_applied(client):
    payload=codex_payload(client,model='persisted',activate=True)
    with patch.object(panel,'run_cc',return_value=(0,'Live sync skipped: client not initialized')):
        r=client.put('/api/codex/providers/same/model',json=payload)
    assert r.status_code==409
    assert '尚未同步' in r.json()['error']
    assert r.json()['saved'] is True and r.json()['applied'] is False
    assert r.json()['stage'] == 'file_sync'
    assert client.get('/api/codex/providers/same/model').json()['fields']['model']=='persisted'


def test_codex_apply_errors_do_not_echo_cli_credentials(client):
    payload = codex_payload(client, activate=True)
    with patch.object(panel, 'run_cc', return_value=(1, 'api_key=CLI-SECRET /private/config/path')):
        r = client.put('/api/codex/providers/same/model', json=payload)
    assert r.status_code == 409 and r.json()['saved'] is True
    assert 'CLI-SECRET' not in r.text and '/private/config/path' not in r.text


def test_codex_save_receipt_and_conflict_are_distinct(client):
    payload = codex_payload(client, model='next-model')
    r = client.put('/api/codex/providers/same/model', json=payload)
    assert r.status_code == 200
    assert r.json()['saved'] is True and r.json()['stage'] == 'saved'
    r = client.put('/api/codex/providers/same/model', json=payload)
    assert r.status_code == 409 and r.json().get('saved') is not True


def test_codex_apply_timeout_reports_committed_save(client):
    payload = codex_payload(client, activate=True)
    with patch.object(panel, 'run_cc', side_effect=panel.HTTPException(504, 'TIMEOUT-SECRET')):
        r = client.put('/api/codex/providers/same/model', json=payload)
    assert r.status_code == 504
    assert r.json()['saved'] is True and r.json()['stage'] == 'apply'
    assert 'TIMEOUT-SECRET' not in r.text


@pytest.mark.parametrize('live_bytes', [b'\xff\xfe',
    b'model_provider="custom"\n[model_providers]\ncustom="invalid-route"'])
def test_codex_malformed_live_file_still_reports_committed_save(client, live_bytes):
    payload = codex_payload(client, activate=True)
    panel.CODEX_CONFIG.write_bytes(live_bytes)
    with patch.object(panel, 'run_cc', return_value=(0, 'applied')):
        response = client.put('/api/codex/providers/same/model', json=payload)
    assert response.status_code == 409
    assert response.json()['saved'] is True and response.json()['stage'] == 'file_sync'


def test_codex_advanced_edit_checks_live_file_after_cli_success(client):
    with panel.database(True) as con:
        con.execute("UPDATE providers SET is_current=1 WHERE app_type='codex'")
    panel.CODEX_CONFIG.write_text('model="old-model"\n')
    with patch.object(panel, 'run_cc', return_value=(0, 'Live sync skipped')):
        r = client.put('/api/providers/same', json={
            'name': 'Saved', 'config': {'config': 'model="saved-model"',
                                      'auth': {'OPENAI_API_KEY': panel.MASK}}})
    assert r.status_code == 409
    assert '已保存' in r.json()['error'] and '尚未同步' in r.json()['error']
    with panel.database() as con:
        cfg = json.loads(con.execute("SELECT settings_config FROM providers WHERE app_type='codex'").fetchone()[0])
    assert cfg['auth']['OPENAI_API_KEY'] == 'original-secret'
    assert cfg['config'] == 'model="saved-model"'


def test_codex_switch_checks_live_file_after_cli_success(client):
    panel.CODEX_CONFIG.write_text('model="old-model"\n')
    with patch.object(panel, 'run_cc', return_value=(0, 'Live sync skipped')):
        r = client.post('/api/providers/same/switch', json={})
    assert r.status_code == 409
    assert '尚未同步' in r.json()['error']


def test_codex_model_apply_checks_provider_identity(client):
    payload = codex_payload(client, model='sample', base_url='https://example.invalid/v1',
                            wire_api='responses', activate=True)
    # Equal model/endpoint values do not prove that the intended provider was selected.
    panel.CODEX_CONFIG.write_text('''model="sample"
model_provider="other"
[model_providers.other]
base_url="https://example.invalid/v1"
wire_api="responses"
''')
    with patch.object(panel, 'run_cc', return_value=(0, 'not synchronized')):
        r = client.put('/api/codex/providers/same/model', json=payload)
    assert r.status_code == 409
