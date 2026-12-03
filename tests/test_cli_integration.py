"""Verify the visual model workflow against the installed CLI, in an isolated home."""
import json
import os
from pathlib import Path
import subprocess
import tomllib

import pytest
import app as panel


@pytest.mark.skipif(not Path(panel.CC).is_file(), reason='cc-switch binary is not installed')
def test_visual_codex_save_updates_real_cli_live_file(tmp_path, monkeypatch):
    codex = tmp_path / '.codex'
    codex.mkdir()
    (codex / 'config.toml').write_text('model = "initial-model"\n')
    env = {'HOME': str(tmp_path), 'PATH': os.environ['PATH'],
           'XDG_CONFIG_HOME': str(tmp_path / '.config'), 'CODEX_HOME': str(codex), 'NO_COLOR': '1'}

    def run(args, selected='codex', timeout=90):
        process = subprocess.run([panel.CC, '--app', selected, *args], env=env,
                                 stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=timeout)
        return process.returncode, (process.stdout + process.stderr).strip()

    code, output = run(['provider', 'add', '--name', 'visual-model-test',
                        '--base-url', 'https://example.invalid/v1', '--api-key', 'isolated-test-key',
                        '--model', 'initial-model'])
    assert code == 0, output
    code, output = run(['use', 'visual-model-test'])
    assert code == 0, output
    monkeypatch.setattr(panel, 'DB', str(tmp_path / '.cc-switch/cc-switch.db'))
    monkeypatch.setattr(panel, 'BACKUPS', tmp_path / 'backups')
    monkeypatch.setattr(panel, 'CODEX_CONFIG', codex / 'config.toml')
    monkeypatch.setattr(panel, 'run_cc', run)
    before = panel.get_codex_model('visual-model-test')
    payload = panel.CodexModel(model='updated-model', reasoning_effort='high',
                               name='Renamed connection', website_url='https://provider.invalid', notes='Edited note',
                               base_url='https://updated.example.invalid/v1', wire_api='responses',
                               revision=before['revision'])
    response = panel.save_codex_model('visual-model-test', payload)
    live = tomllib.loads(panel.CODEX_CONFIG.read_text())
    assert live['model'] == 'updated-model'
    assert live['model_reasoning_effort'] == 'high'
    assert live['model_providers'][live['model_provider']]['base_url'] == 'https://updated.example.invalid/v1'
    assert response['applied'] is True
    assert response['live']['model'] == 'updated-model'
    diagnostics = panel.codex_diagnostics('visual-model-test')
    assert diagnostics['status'] == 'matched'
    assert diagnostics['session_status'] == 'unverified'
    assert 'isolated-test-key' not in json.dumps(diagnostics)
    saved_detail = panel.get_codex_model('visual-model-test')
    assert saved_detail['name'] == 'Renamed connection'
    assert saved_detail['website_url'] == 'https://provider.invalid'
    assert saved_detail['notes'] == 'Edited note'
    assert saved_detail['connection_metadata'] is True

    # The advanced editor and connection switch must verify the same live file.
    saved = panel.get_provider('visual-model-test')
    saved['config']['config'] = panel.patch_toml(saved['config']['config'], (), 'model', 'advanced-model')
    panel.edit_provider('visual-model-test', panel.Provider(
        name=saved['name'], config=saved['config'], notes='keep notes', website_url='https://example.invalid'))
    assert panel.read_live_codex()['model'] == 'advanced-model'
    code, output = run(['provider', 'add', '--name', 'other-test', '--base-url',
                        'https://other.invalid/v1', '--api-key', 'other-test-key', '--model', 'other-model'])
    assert code == 0, output
    code, output = run(['use', 'other-test'])
    assert code == 0, output
    response = panel.provider_action('visual-model-test', 'switch')
    assert response['live']['model'] == 'advanced-model'
    assert response['live']['base_url'] == 'https://updated.example.invalid/v1'
    reread = panel.get_provider('visual-model-test')
    assert reread['notes'] == 'keep notes'
    assert reread['website_url'] == 'https://example.invalid'
    live = tomllib.loads(panel.CODEX_CONFIG.read_text())
    assert live['model_providers'][live['model_provider']]['experimental_bearer_token'] == 'isolated-test-key'
    with panel.database() as con:
        cfg = json.loads(con.execute("SELECT settings_config FROM providers WHERE app_type='codex' AND id='visual-model-test'").fetchone()[0])
    assert cfg['auth']['OPENAI_API_KEY'] == 'isolated-test-key'
