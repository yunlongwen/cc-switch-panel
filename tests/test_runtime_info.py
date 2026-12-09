"""Build identity tests never touch user configuration or a running service."""
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys

import pytest
from runtime_info import BUILD_SOURCES

ROOT = Path(__file__).resolve().parents[1]


def runtime_module():
    spec = importlib.util.spec_from_file_location('tested_runtime_info', ROOT / 'runtime_info.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def copy_sources(tmp_path):
    for name in BUILD_SOURCES:
        destination = tmp_path / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, destination)


def test_codex_resource_endpoints_are_advertised(tmp_path):
    capabilities = runtime_module().load_runtime(tmp_path)['capabilities']['codex']
    assert capabilities['mcp_management'] is True
    assert capabilities['skills_management'] is True


def test_build_covers_backend_shell_and_frontend(tmp_path):
    runtime = runtime_module()
    copy_sources(tmp_path)
    build = runtime.source_build_id(tmp_path)
    for name in ('VERSION', 'app.py', 'models_json_manager.py', 'skill_marketplace.py', 'ui/shell.html', 'static/app.js'):
        target = tmp_path / name
        old = target.read_bytes()
        target.write_bytes(old + b'\n# changed\n')
        assert runtime.source_build_id(tmp_path) != build
        target.write_bytes(old)
    subprocess.run([sys.executable, str(tmp_path / 'scripts/build_frontend.py')], check=True, capture_output=True)
    manifest = json.loads((tmp_path / 'runtime-build.json').read_text())
    assert manifest == {'build_id': build, 'version': '0.1.0'}
    assert f'name="ccswitch-build" content="{build}"' in (tmp_path / 'index.html').read_text()


def test_runtime_exposes_release_version(tmp_path):
    runtime = runtime_module()
    copy_sources(tmp_path)
    assert runtime.load_runtime(tmp_path)['version'] == '0.1.0'
    (tmp_path / 'VERSION').write_text('not-a-version\n')
    assert runtime.load_runtime(tmp_path)['version'] is None


@pytest.mark.parametrize('manifest', [None, '{', '{}', '{"build_id": "bad"}',
                                    '{"build_id": "000000000000"}', '[]'])
def test_missing_invalid_or_stale_manifest_is_unknown(tmp_path, manifest):
    runtime = runtime_module()
    copy_sources(tmp_path)
    if manifest is not None:
        (tmp_path / 'runtime-build.json').write_text(manifest)
    assert runtime.load_runtime(tmp_path)['build_id'] is None


def test_snapshot_does_not_change_when_disk_rebuilt(tmp_path):
    runtime = runtime_module()
    copy_sources(tmp_path)
    manifest = tmp_path / 'runtime-build.json'
    old_build = runtime.source_build_id(tmp_path)
    manifest.write_text(json.dumps({'build_id': old_build}))
    snapshot = runtime.load_runtime(tmp_path)
    assert snapshot['build_id'] == old_build
    target = tmp_path / 'static/app.js'
    target.write_text(target.read_text() + '\n// next build\n')
    # Stale manifest must not label changed code as the old build.
    assert runtime.load_runtime(tmp_path)['build_id'] is None
    new_build = runtime.source_build_id(tmp_path)
    manifest.write_text(json.dumps({'build_id': new_build}))
    assert snapshot['build_id'] == old_build
    assert runtime.load_runtime(tmp_path)['build_id'] == new_build
