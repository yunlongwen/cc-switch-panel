"""Public build identity and capabilities; no access to user configuration."""
import hashlib
import json
import re
from pathlib import Path

BUILD_SOURCES = (
    'app.py', 'runtime_info.py', 'panel_settings.py', 'model_catalog.py', 'models_json_manager.py',
    'codex_diagnostics.py', 'codex_connection_validation.py', 'skill_marketplace.py', 'scripts/build_frontend.py',
    'ui/shell.html', 'static/app.css', 'static/app.js',
)


def source_build_id(root: Path):
    digest = hashlib.sha256()
    for name in BUILD_SOURCES:
        content = (root / name).read_bytes()
        digest.update(name.encode() + b'\0' + str(len(content)).encode() + b'\0' + content)
    return digest.hexdigest()[:12]


def load_runtime(root: Path):
    build_id = None
    try:
        manifest = json.loads((root / 'runtime-build.json').read_text(encoding='utf-8'))
        candidate = manifest.get('build_id') if isinstance(manifest, dict) else None
        if isinstance(candidate, str) and re.fullmatch('[0-9a-f]{12}', candidate) and candidate == source_build_id(root):
            build_id = candidate
    except (OSError, ValueError):
        pass
    return {'ok': True, 'api_version': 1, 'build_id': build_id, 'capabilities': {'codex': {
        'model_save': True, 'connection_metadata': True, 'connection_auth': True, 'file_readback': True, 'diagnostics': True,
        'connection_validation': True, 'mcp_management': True, 'skills_management': True}}}
