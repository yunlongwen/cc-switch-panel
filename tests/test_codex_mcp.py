import json
import os
import subprocess
import tomllib
from pathlib import Path

import pytest

import app as panel
from test_app import client as base_client


MCP = '/api/codex/mcp'
PAYLOAD = {'id': 'tool', 'name': 'Tool', 'description': 'A shared tool',
           'config': {'command': 'node', 'env': {'LICENSE': 'private-value'}},
           'create': True, 'enabled_codex': True}


@pytest.fixture
def client(base_client, tmp_path, monkeypatch):
    monkeypatch.setenv('HOME', str(tmp_path))
    monkeypatch.setenv('CODEX_HOME', str(tmp_path / '.codex'))
    monkeypatch.delenv('CC_SWITCH_TEST_HOME', raising=False)
    monkeypatch.delenv('CC_SWITCH_CONFIG_DIR', raising=False)
    db = tmp_path / '.cc-switch/cc-switch.db'
    db.parent.mkdir()
    Path(panel.DB).rename(db)
    monkeypatch.setattr(panel, 'DB', db)
    config = tmp_path / '.codex/config.toml'
    config.parent.mkdir()
    monkeypatch.setattr(panel, 'CODEX_CONFIG', config)
    return base_client


@pytest.mark.parametrize('mismatch', ['db', 'config'])
def test_cli_path_mismatch_blocks_mcp_before_any_write(client, tmp_path, monkeypatch, mismatch):
    if mismatch == 'db':
        monkeypatch.setenv('CC_SWITCH_CONFIG_DIR', str(tmp_path / 'other-db'))
    else:
        monkeypatch.setattr(panel, 'CODEX_CONFIG', tmp_path / 'other.toml')
    calls = []
    monkeypatch.setattr(panel, 'run_cc', lambda *args: (calls.append(args) or 0, ''))
    assert client.put(MCP, json=PAYLOAD).status_code == 409
    assert client.post(MCP + '/sync', json={'id': 'tool'}).status_code == 409
    data = client.get(MCP).json()
    assert data['write_error'] and data['items'] == []
    assert not calls and not panel.BACKUPS.exists()


def test_saved_failure_retry_and_credential_drift(client, monkeypatch):
    monkeypatch.setattr(panel, 'run_cc', lambda *args: (1, 'private CLI output'))
    panel.CODEX_CONFIG.write_text('model = "keep"\n')
    saved = client.put(MCP, json=PAYLOAD)
    assert saved.status_code == 200
    assert saved.json()['saved'] and not saved.json()['synced']
    assert 'private' not in saved.text
    listed = client.get(MCP)
    assert 'private' not in listed.text
    item = listed.json()['items'][0]
    assert item['server_config']['env']['LICENSE'] == panel.MASK
    assert item['sync_status'] == 'mismatch'

    monkeypatch.setattr(panel, 'run_cc', lambda *args: (0, 'ok'))
    panel.CODEX_CONFIG.write_text('[mcp_servers.tool]\ncommand = "node"\nenv = { LICENSE = "stale" }')
    retry = client.post(MCP + '/sync', json={'id': 'tool'})
    assert retry.status_code == 200 and not retry.json()['synced']
    assert retry.json()['sync_status'] == 'mismatch'
    assert 'stale' not in retry.text and 'private' not in retry.text
    panel.CODEX_CONFIG.write_text(panel.CODEX_CONFIG.read_text().replace('stale', 'private-value'))
    assert client.post(MCP + '/sync', json={'id': 'tool'}).json()['synced']
    assert len(list(panel.BACKUPS.glob('*.db'))) == 1


def test_mcp_identity_and_invalid_config_do_not_overwrite(client, monkeypatch):
    monkeypatch.setattr(panel, 'run_cc', lambda *args: (1, 'error'))
    assert client.put(MCP, json={**PAYLOAD, 'create': False}).status_code == 404
    assert client.post(MCP + '/sync', json={'id': 'unknown'}).status_code == 404
    assert client.put(MCP, json=PAYLOAD).status_code == 200
    assert client.put(MCP, json={**PAYLOAD, 'name': 'Duplicate'}).status_code == 409
    for config in ({}, {'command': ' '}, {'command': 'node', 'url': 'https://example.invalid'},
                   {'command': 'node', 'env': {'missing': panel.MASK}},
                   {'command': 'node', 'args': panel.MASK},
                   {'command': 'node', 'env': {'unexpected': 123}},
                   {'command': 'node', 'args': 'invalid'},
                   {'url': 'https://example.invalid', 'headers': {'X': 'a'}, 'http_headers': {'X': 'b'}}):
        assert client.put(MCP, json={**PAYLOAD, 'create': False, 'config': config}).status_code == 400
    malformed = dict(PAYLOAD)
    del malformed['id']
    response = client.put(MCP, json=malformed)
    assert response.status_code == 422 and 'private-value' not in response.text
    assert client.get(MCP).json()['items'][0]['name'] == 'Tool'


def test_create_with_live_only_id_preserves_server(client, monkeypatch):
    text = '[mcp_servers.tool]\ncommand = "external"'
    panel.CODEX_CONFIG.write_text(text)
    monkeypatch.setattr(panel, 'run_cc', lambda *args: (1, 'unexpected'))
    assert client.put(MCP, json=PAYLOAD).status_code == 409
    assert client.get(MCP).json()['items'] == []
    assert panel.CODEX_CONFIG.read_text() == text


def test_malformed_live_file_preserved_after_save(client, monkeypatch):
    panel.CODEX_CONFIG.write_text('model = "unfinished')
    monkeypatch.setattr(panel, 'run_cc', lambda *args: pytest.fail('malformed file must be preserved'))
    response = client.put(MCP, json=PAYLOAD)
    assert response.status_code == 200
    assert response.json()['saved'] and not response.json()['synced']
    assert response.json()['sync_status'] == 'unverified'
    assert panel.CODEX_CONFIG.read_text() == 'model = "unfinished'


@pytest.mark.skipif(not Path(panel.CC).is_file(), reason='cc-switch binary is not installed')
def test_isolated_cli_edit_disable_and_enable(client, tmp_path, monkeypatch):
    home = tmp_path / 'cli-home'
    monkeypatch.setenv('HOME', str(home))
    codex = home / 'custom-codex'
    codex.mkdir(parents=True)
    config = codex / 'config.toml'
    config.write_text('model = "original"\n[mcp_servers.unmanaged]\ncommand = "keep"\n')
    claude = home / '.claude.json'
    claude.write_text('{"mcpServers":{"tool":{"command":"leave-alone"}}}')
    env = {'HOME': str(home), 'CODEX_HOME': str(codex), 'PATH': os.environ['PATH'],
           'XDG_CONFIG_HOME': str(home / '.config'), 'NO_COLOR': '1',
           'CC_SWITCH_CONFIG_DIR': str(home / 'custom-cc-switch')}
    monkeypatch.setenv('CC_SWITCH_CONFIG_DIR', env['CC_SWITCH_CONFIG_DIR'])
    monkeypatch.setenv('CODEX_HOME', str(codex))

    def run(args, selected='codex', timeout=90):
        proc = subprocess.run([panel.CC, '--app', selected, *args], env=env, cwd=home,
                              capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=timeout)
        return proc.returncode, proc.stdout + proc.stderr

    assert run(['mcp', 'list'])[0] == 0
    cli_root = Path(env['CC_SWITCH_CONFIG_DIR'])
    settings = cli_root / 'settings.json'
    settings.write_text(json.dumps({**json.loads(settings.read_text()), 'codexConfigDir': str(codex)}))
    monkeypatch.setattr(panel, 'DB', cli_root / 'cc-switch.db')
    monkeypatch.setattr(panel, 'CODEX_CONFIG', config)
    monkeypatch.setattr(panel, 'run_cc', run)
    old = {'type': 'http', 'url': 'https://example.invalid/mcp', 'headers': {'X-Custom': 'private-value'}}
    with panel.database(True) as con:
        con.execute('INSERT INTO mcp_servers(id,name,server_config,enabled_claude,enabled_codex) VALUES(?,?,?,1,1)',
                    ('tool', 'Test', json.dumps(old)))

    listed = client.get(MCP)
    assert listed.status_code == 200 and 'private-value' not in listed.text
    cfg = listed.json()['items'][0]['server_config']
    assert cfg['headers']['X-Custom'] == panel.MASK
    cfg['url'] += '/updated'
    edit = {**PAYLOAD, 'config': cfg, 'create': False}
    for enabled in (True, False, True):
        response = client.put(MCP, json={**edit, 'enabled_codex': enabled})
        assert response.status_code == 200 and response.json()['synced']
        assert 'private-value' not in response.text
        live = tomllib.loads(config.read_text())
        assert live['model'] == 'original' and live['mcp_servers']['unmanaged'] == {'command': 'keep'}
        if enabled:
            assert live['mcp_servers']['tool'] == {'url': cfg['url'], 'http_headers': old['headers']}
        else:
            assert 'tool' not in live['mcp_servers']
        assert claude.read_text() == '{"mcpServers":{"tool":{"command":"leave-alone"}}}'
        with panel.database() as con:
            row = con.execute('SELECT * FROM mcp_servers WHERE id=?', ('tool',)).fetchone()
        assert row['enabled_claude'] == 1 and row['enabled_codex'] == enabled
        assert json.loads(row['server_config'])['headers'] == old['headers']
        assert client.get(MCP).json()['items'][0]['sync_status'] == 'matched'
