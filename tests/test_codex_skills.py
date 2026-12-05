import os
import io
import json
import zipfile
from pathlib import Path
import shutil
import sqlite3
import subprocess

import pytest
import app as panel
from test_app import ASGIClient


@pytest.fixture
def skills(tmp_path, monkeypatch):
    monkeypatch.setenv('HOME', str(tmp_path))
    monkeypatch.delenv('CC_SWITCH_TEST_HOME', raising=False)
    monkeypatch.delenv('CC_SWITCH_CONFIG_DIR', raising=False)
    monkeypatch.setenv('CODEX_HOME', str(tmp_path / '.codex'))
    monkeypatch.setenv('XDG_CONFIG_HOME', str(tmp_path / '.config'))
    path = tmp_path / '.cc-switch/cc-switch.db'
    monkeypatch.setattr(panel, 'DB', path)
    monkeypatch.setattr(panel, 'BACKUPS', tmp_path / 'backups')
    async def inline(func, *args, **kwargs):
        return func(*args)
    import anyio.to_thread
    monkeypatch.setattr(anyio.to_thread, 'run_sync', inline)
    panel.command_help.cache_clear()
    yield ASGIClient(), path
    panel.command_help.cache_clear()


def seed(path):
    with sqlite3.connect(path) as con:
        con.execute("INSERT INTO skills(id,name,directory,enabled_claude) VALUES ('local:demo','Demo','demo',1)")
    manifest = path.parent / 'skills/demo/SKILL.md'
    manifest.parent.mkdir(parents=True)
    manifest.write_text('---\nname: demo\ndescription: Example\n---\nDemo\n')


@pytest.mark.parametrize('mismatch', ['db', 'codex_home'])
def test_cli_path_mismatch_blocks_shared_skill_action(skills, tmp_path, monkeypatch, mismatch):
    client, path = skills
    path.parent.mkdir()
    with sqlite3.connect(path) as con:
        con.execute('CREATE TABLE skills (id TEXT,name TEXT,directory TEXT,enabled_claude INTEGER,enabled_codex INTEGER DEFAULT 0)')
    seed(path)
    if mismatch == 'db':
        monkeypatch.setenv('CC_SWITCH_CONFIG_DIR', str(tmp_path / 'other-db'))
    else:
        monkeypatch.setenv('CODEX_HOME', str(tmp_path / 'other-codex'))
    calls = []
    def run(args, *a, **kw):
        calls.append(args)
        return 0, 'Commands:\n  uninstall  Uninstall a skill'
    monkeypatch.setattr(panel, 'run_cc', run)
    route = '/api/codex/skills'
    listed = client.get(route).json()
    assert listed['write_error'] and not listed['capabilities']['uninstall']
    assert client.post(route + '/uninstall', json={'spec': 'local:demo'}).status_code == 409
    assert not calls and not panel.BACKUPS.exists()
    assert (path.parent / 'skills/demo/SKILL.md').is_file()


@pytest.mark.skipif(not Path(panel.CC).is_file(), reason='cc-switch is unavailable')
@pytest.mark.parametrize('method', ['symlink','copy'])
def test_installed_enable_sync_disable_uninstall_with_real_cli(skills, tmp_path, monkeypatch, method):
    client, path = skills
    env = {k: os.environ[k] for k in ('HOME', 'PATH', 'CODEX_HOME', 'XDG_CONFIG_HOME')}
    def isolated(args, selected='codex', timeout=90):
        p = subprocess.run([panel.CC, '--app', selected, *args], env=env,
                           capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL)
        return p.returncode, (p.stdout + p.stderr).strip()
    monkeypatch.setattr(panel, 'run_cc', isolated)
    assert isolated(['skills', 'list'])[0] == 0
    assert isolated(['skills', 'sync-method', method])[0] == 0
    seed(path)
    route = '/api/codex/skills'
    inventory = client.get(route)
    assert inventory.status_code == 200
    listing = inventory.json()
    assert all(listing['capabilities'][a] for a in ('enable', 'disable', 'sync', 'discover'))
    item, = listing['items']
    assert item['installed'] and not item['enabled_codex']
    assert item['other_apps'] == ['claude'] and item['source_status'] == 'present'
    assert item['live_status'] == 'absent'
    live = tmp_path / '.codex/skills/demo'
    for action in ('enable', 'sync', 'disable'):
        if action == 'sync':
            if live.is_symlink():
                live.unlink()
            else:
                shutil.rmtree(live)
        data = {} if action == 'sync' else {'spec': item['id']}
        response = client.post(f'{route}/{action}', json=data)
        assert response.status_code == 200, response.text
        assert response.json()['stage'] == 'verified'
        current, = client.get(route).json()['items']
        assert current['enabled_codex'] is (action != 'disable')
        assert current['other_apps'] == ['claude']
        assert (live / 'SKILL.md').is_file() is (action != 'disable')
    with sqlite3.connect(path) as con:
        con.execute('UPDATE skill_repos SET enabled=0')
    assert 'demo' in client.post(route+'/discover', json={}).json()['output']
    assert client.post(route+'/uninstall', json={'spec':item['id']}).json()['stage'] == 'verified'
    assert client.get(route).json()['items'] == []
    assert not (path.parent / 'skills/demo').exists()


def test_unsupported_operations_and_verification_failure(skills, monkeypatch):
    client, path = skills
    path.parent.mkdir()
    with sqlite3.connect(path) as con:
        con.execute('CREATE TABLE skills (id TEXT,name TEXT,directory TEXT,enabled_claude INTEGER,enabled_codex INTEGER DEFAULT 0)')
    seed(path)
    calls = []
    def run(args, selected='codex', timeout=90):
        calls.append(args)
        if args[-1] == '--help':
            return 0, 'Commands:\n  enable  Enable a skill\n  discover  Discover skills\n'
        if args[1] == 'discover':
            return 1, 'repository unavailable'
        with sqlite3.connect(path) as con:
            con.execute('UPDATE skills SET enabled_codex=1')
        return 0, 'done'
    monkeypatch.setattr(panel, 'run_cc', run)
    route = '/api/codex/skills'
    response = client.get(route)
    assert response.status_code == 200
    assert response.json()['capabilities']['install'] is False
    assert client.post(route+'/install', json={'spec':'org/repo:demo'}).status_code == 400
    failure = client.post(route+'/enable', json={'spec':'local:demo'})
    assert failure.status_code == 409
    assert failure.json()['stage'] == 'file_sync'
    assert client.get(route).json()['items'][0]['enabled_codex']
    remote = client.post(route+'/discover', json={'spec':'--example'})
    assert remote.status_code >= 400 and remote.json()['stage'] == 'apply'
    assert 'repository unavailable' in remote.json()['error']
    assert ['skills', 'discover', '--', '--example'] in calls
    assert not any(args[1] == 'install' for args in calls)


def test_shared_repository_install_update_checks_actual_manifest(skills, tmp_path, monkeypatch):
    client, path = skills
    path.parent.mkdir()
    with sqlite3.connect(path) as con:
        con.execute('''CREATE TABLE skills (id TEXT,name TEXT,directory TEXT,repo_owner TEXT,repo_name TEXT,
                     enabled_codex INTEGER,enabled_claude INTEGER)''')
    source = path.parent / 'skills/demo/SKILL.md'
    live = tmp_path / '.codex/skills/demo/SKILL.md'
    def run(args, selected='codex', timeout=90):
        assert selected == 'codex'
        if args[-1] == '--help':
            return 0, 'Commands:\n  install  Install a skill\n  update  Update a skill'
        if args == ['skills', 'install', '--', 'org/repo:demo']:
            with sqlite3.connect(path) as con:
                con.execute("INSERT INTO skills VALUES ('repo:demo','Demo','demo','org','repo',1,1)")
            for manifest in (source, live):
                manifest.parent.mkdir(parents=True)
                manifest.write_text('First version')
        else:
            assert args == ['skills', 'update', '--', 'repo:demo']
            source.write_text('Second version')
        return 0, 'completed'
    monkeypatch.setattr(panel, 'run_cc', run)
    route = '/api/codex/skills'
    assert client.post(route+'/install', json={'spec':'org/repo:demo'}).json()['stage'] == 'verified'
    current, = client.get(route).json()['items']
    assert current['source'] == 'org/repo'
    failed = client.post(route+'/update', json={'spec': current['id']})
    assert failed.status_code == 409
    assert failed.json()['stage'] == 'file_sync'
    live.write_bytes(source.read_bytes())
    assert client.post(route+'/update', json={'spec': current['id']}).json()['stage'] == 'verified'


@pytest.mark.parametrize(('action', 'target'), [
    ('enable', '.codex/skills'), ('disable', '.codex/skills'), ('sync', '.codex/skills'),
    ('install', '.codex/skills'), ('update', '.claude/skills'), ('uninstall', '.gemini/skills'),
])
def test_foreign_files_survive_cli_operations(skills, tmp_path, monkeypatch, action, target):
    client, path = skills
    path.parent.mkdir()
    with sqlite3.connect(path) as con:
        con.execute('''CREATE TABLE skills(id TEXT,name TEXT,directory TEXT,enabled_claude INTEGER,
                     enabled_codex INTEGER DEFAULT 0,repo_owner TEXT,repo_name TEXT)''')
    seed(path)
    with sqlite3.connect(path) as con:
        con.execute("UPDATE skills SET repo_owner='org',repo_name='repo',enabled_codex=?", (action!='enable',))
    directory = 'new' if action == 'install' else 'demo'
    live = tmp_path / target / directory
    live.mkdir(parents=True)
    (live / 'SKILL.md').write_bytes((path.parent / 'skills/demo/SKILL.md').read_bytes())
    (live / 'handwritten.txt').write_text('preserve me')
    executed = []
    def run(args, selected='codex', timeout=90):
        if args[-1] == '--help':
            return 0, f'Commands:\n  {action}  Skill operation'
        executed.append(args)
        return 0, ''
    monkeypatch.setattr(panel, 'run_cc', run)
    spec = 'org/repo:new' if action == 'install' else 'local:demo'
    response = client.post('/api/codex/skills/'+action, json={} if action=='sync' else {'spec':spec})
    assert response.status_code == 409
    assert not executed
    assert (live / 'handwritten.txt').read_text() == 'preserve me'


@pytest.mark.parametrize(('agent','variable'), [('claude','CLAUDE_CONFIG_DIR'),('hermes','HERMES_HOME'),('pi','PI_CODING_AGENT_DIR')])
def test_nondefault_shared_agent_skill_destinations(skills, tmp_path, monkeypatch, agent, variable):
    base = tmp_path / 'custom-agent-home'
    monkeypatch.setenv(variable,str(base))
    targets = panel.shared_skill_destinations()
    assert targets[agent] == base / 'skills'


def market_archive(entries):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w') as archive:
        for name, content in entries:
            archive.writestr('repo-main/' + name, content)
    return stream.getvalue()


def test_market_search_filters_sources_and_never_mutates(skills, monkeypatch):
    client, path = skills
    rows = [
        {'source':'org/repo','skillId':'demo','name':'Demo','installs':42},
        {'source':'open.example.com','skillId':'demo','name':'Demo','installs':1},
        {'source':'../repo','skillId':'demo','name':'Demo','installs':1},
    ]
    def download(url, *args):
        assert url == 'https://skills.sh/api/search?q=react+%26+ui&limit=30'
        return json.dumps({'skills':rows}).encode()
    monkeypatch.setattr(panel.marketplace, 'download', download)
    response = client.get('/api/codex/skills/marketplace', params={'q':'react & ui'})
    assert response.status_code == 200
    assert response.json()['items'] == rows[:1]
    assert not path.exists()


def test_market_search_rejects_short_query_before_network(skills, monkeypatch):
    client, _ = skills
    monkeypatch.setattr(panel.marketplace, 'download', lambda *args: b'{"skills":[]}')
    assert client.get('/api/codex/skills/marketplace', params={'q': ' x '}).status_code == 400


@pytest.mark.skipif(not Path(panel.CC).is_file(), reason='cc-switch is unavailable')
@pytest.mark.parametrize('fault', ['', 'collision', 'ambiguous', 'traversal', 'disabled', 'external_edit'])
def test_market_install_with_native_cli(skills, tmp_path, monkeypatch, fault):
    client, path = skills
    assert panel.run_cc(['skills','list'])[0] == 0
    with sqlite3.connect(path) as con:
        repos = con.execute('SELECT * FROM skill_repos ORDER BY owner').fetchall()
    key = 'org/repo:demo'
    manifest = '---\nname: "demo:example"\ndescription: Try it\n---\n'
    entries = [('skills/unrelated/SKILL.md', manifest), ('skills/unrelated/notes.txt','Read me'),
               ('skills/demo/SKILL.md', '---\nname: impostor\n---\n')]
    if fault == 'ambiguous':
        entries.append(('other/SKILL.md',manifest))
    if fault == 'traversal':
        entries.append(('skills/unrelated/../foreign','malformed'))
    if fault == 'disabled':
        monkeypatch.setattr(panel, 'run_skill_command', lambda args: (_ for _ in ()).throw(panel.HTTPException(400,'enable failed')))
    if fault == 'external_edit':
        def edit_and_fail(args):
            with sqlite3.connect(path) as con:
                con.execute('UPDATE skills SET description=? WHERE id=?', ('User change', key))
            raise panel.HTTPException(400, 'enable interrupted')
        monkeypatch.setattr(panel, 'run_skill_command', edit_and_fail)
    live = tmp_path / '.codex/skills/demo'
    if fault == 'collision':
        live.mkdir(parents=True)
        (live / 'own').write_text('Keep')
    def download(url, *args):
        if url == 'https://api.github.com/repos/org/repo':
            return b'{"default_branch":"stable"}'
        assert url == 'https://codeload.github.com/org/repo/zip/refs/heads/stable'
        return market_archive(entries)
    monkeypatch.setattr(panel.marketplace, 'download', download)
    route = '/api/codex/skills'
    response = client.post(route+'/marketplace/install', json={'source':'org/repo','skillId':'demo','name':'demo:example'})
    with sqlite3.connect(path) as con:
        assert con.execute('SELECT * FROM skill_repos ORDER BY owner').fetchall() == repos
        record = con.execute('SELECT id,repo_branch,readme_url,enabled_codex,enabled_claude FROM skills').fetchall()
    if fault:
        assert response.status_code >= 400, response.text
        if fault == 'external_edit':
            with sqlite3.connect(path) as con:
                assert con.execute('SELECT description FROM skills WHERE id=?', (key,)).fetchone() == ('User change',)
            assert (path.parent / 'skills/demo/SKILL.md').read_text() == manifest
            return
        assert not record
        assert not (path.parent / 'skills/demo').exists()
        if fault == 'collision':
            assert (live / 'own').read_text() == 'Keep'
        else:
            assert not live.exists()
        return
    assert response.status_code == 200, response.text
    assert response.json()['stage'] == 'verified'
    assert record == [(key,'stable','https://github.com/org/repo/blob/stable/skills/unrelated/SKILL.md',1,0)]
    assert (live/'notes.txt').read_text() == 'Read me'
    assert client.post(route+'/uninstall',json={'spec':key}).status_code == 200
    assert not live.exists()
