import sqlite3
import shutil
from pathlib import Path

import pytest

import app as panel
from test_codex_skills import seed, skills


pytestmark = pytest.mark.skipif(not Path(panel.CC).is_file(), reason='cc-switch is unavailable')


def command(action, **values):
    return {'path': ['skills', action], 'values': values, 'confirmed': True}


def test_workbench_scope_and_verified_codex_changes(skills, tmp_path):
    client, path = skills
    for action, scope in [('list', 'read_only'), ('disable', 'agent'), ('uninstall', 'shared'),
                          ('install', 'shared'), ('update', 'shared'), ('enable', 'agent')]:
        assert client.get('/api/commands?path=skills/' + action).json().get('scope') == scope

    listing = client.post('/api/commands', json={'path': ['skills', 'list']})
    assert listing.status_code == 200 and 'output' in listing.json()
    seed(path)
    assert client.post('/api/codex/skills/enable', json={'spec': 'local:demo'}).status_code == 200
    disabled = client.post('/api/commands', json=command('disable', **{'<SPEC>': 'demo', '--apps': 'codex'}))
    assert disabled.status_code == 200 and disabled.json()['stage'] == 'verified'
    row, = client.get('/api/codex/skills').json()['items']
    assert not row['enabled_codex'] and row['other_apps'] == ['claude']
    assert not (tmp_path / '.codex/skills/demo').exists()
    removed = client.post('/api/commands', json=command('uninstall', **{'<SPEC>': 'local:demo'}))
    assert removed.status_code == 200 and removed.json()['stage'] == 'verified'
    assert client.get('/api/codex/skills').json()['items'] == []
    assert not (path.parent / 'skills/demo').exists()


@pytest.mark.parametrize(('values', 'field'), [
    ({}, '<SPEC>'),
    ({'<SPEC>': ['demo', 'another']}, '<SPEC>'),
    ({'<SPEC>': 'unknown'}, '<SPEC>'),
    ({'<SPEC>': 'demo', '--apps': 'codex,claude'}, '--apps'),
    ({'<SPEC>': {'bad': 'sensitive-test-value'}}, '<SPEC>'),
])
def test_workbench_rejects_invalid_skill_field_before_writing(skills, values, field):
    client, path = skills
    assert panel.run_cc(['skills', 'list'])[0] == 0
    seed(path)
    response = client.post('/api/commands', json=command('disable', **values))
    assert 400 <= response.status_code < 500 and response.json().get('field') == field
    assert 'sensitive-test-value' not in response.text
    assert not panel.BACKUPS.exists()
    row, = client.get('/api/codex/skills').json()['items']
    assert row['other_apps'] == ['claude'] and row['source_status'] == 'present'


def test_workbench_guards_ambiguous_and_foreign_skill_targets(skills, tmp_path):
    client, path = skills
    assert panel.run_cc(['skills', 'list'])[0] == 0
    seed(path)
    with sqlite3.connect(path) as con:
        con.execute("INSERT INTO skills(id,name,directory) VALUES ('demo','Second','second')")
    ambiguous = client.post('/api/commands', json=command('uninstall', **{'<SPEC>': 'demo'}))
    assert ambiguous.status_code == 409 and ambiguous.json()['field'] == '<SPEC>'
    assert not panel.BACKUPS.exists()
    foreign = tmp_path / '.claude/skills/demo/SKILL.md'
    foreign.parent.mkdir(parents=True)
    foreign.write_text('Independently maintained')
    guarded = client.post('/api/commands', json=command('uninstall', **{'<SPEC>': 'local:demo'}))
    assert guarded.status_code == 409
    assert foreign.read_text() == 'Independently maintained'
    assert len(client.get('/api/codex/skills').json()['items']) == 2
    assert not panel.BACKUPS.exists()


def test_workbench_skill_timeout_preserves_http_status_without_retry(skills, monkeypatch):
    client, path = skills
    assert panel.run_cc(['skills', 'list'])[0] == 0
    seed(path)
    invoked = []
    run_cc = panel.run_cc

    def timeout(args, *a, **kw):
        if args[:2] == ['skills', 'disable'] and '--help' not in args:
            invoked.append(args)
            raise panel.HTTPException(504, 'timeout')
        return run_cc(args, *a, **kw)

    monkeypatch.setattr(panel, 'run_cc', timeout)
    response = client.post('/api/commands', json=command('disable', **{'<SPEC>': 'demo'}))
    assert response.status_code == 504 and response.json().get('stage') == 'apply'
    assert invoked == [['skills', 'disable', '--', 'local:demo']]
    assert client.get('/api/codex/skills').json()['items'][0]['source_status'] == 'present'


def test_shared_uninstall_checks_other_agent_files(skills, tmp_path, monkeypatch):
    client, path = skills
    assert panel.run_cc(['skills', 'list'])[0] == 0
    seed(path)
    source = path.parent / 'skills/demo'
    claude = tmp_path / '.claude/skills/demo'
    shutil.copytree(source, claude)
    run_cc = panel.run_cc

    def incomplete(args, *a, **kw):
        if args == ['skills', 'uninstall', '--', 'local:demo']:
            with sqlite3.connect(path) as con:
                con.execute("DELETE FROM skills WHERE id='local:demo'")
            shutil.rmtree(source)
            return 0, 'removed'
        return run_cc(args, *a, **kw)

    monkeypatch.setattr(panel, 'run_cc', incomplete)
    response = client.post('/api/commands', json=command('uninstall', **{'<SPEC>': 'demo'}))
    assert response.status_code == 409 and response.json().get('stage') == 'file_sync'
    assert (claude / 'SKILL.md').is_file()


def test_other_workspaces_keep_native_disable_app_selection(skills):
    client, path = skills
    assert panel.run_cc(['skills', 'list'])[0] == 0
    seed(path)
    response = client.post('/api/commands?app=gemini',
                           json=command('disable', **{'<SPEC>': 'demo', '--apps': 'claude'}))
    assert response.status_code == 200 and 'output' in response.json()
    row, = client.get('/api/codex/skills').json()['items']
    assert row['other_apps'] == []
