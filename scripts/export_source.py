#!/usr/bin/env python3
"""Create a deterministic, reviewable source archive without publishing it."""
import argparse
import gzip
import json
import os
from pathlib import Path, PurePosixPath
import re
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PROJECT_SLUG = 'cc-switch-panel'
ARCHIVE_FILENAME = f'{PROJECT_SLUG}-source.tar.gz'
sys.path.insert(0, str(ROOT))

from runtime_info import load_runtime

ROOT_FILES = (
    'DESIGN.md', 'README.md', 'README_ZH.md', 'LICENSE', 'CONTRIBUTING.md', 'SECURITY.md',
    'THIRD_PARTY_NOTICES.md', 'CHANGELOG.md', 'VERSION', '.gitignore', '.env.example',
    'requirements.txt', 'requirements-dev.txt', 'Makefile', 'app.py', 'runtime_info.py',
    'panel_settings.py', 'model_catalog.py', 'models_json_manager.py', 'codex_diagnostics.py',
    'codex_connection_validation.py', 'skill_marketplace.py', 'runtime-build.json', 'index.html',
)
SOURCE_DIRECTORIES = (
    'ui', 'static', 'tests', 'docs', 'deploy', '.github', 'scripts',
)
EXCLUDED_PARTS = {
    '.git', '.pytest_cache', '__pycache__', '.superpowers-codex', 'node_modules',
    'backups', 'dist', 'target', 'superpowers',
}
# These are local runtime aliases/records, not application source files.
EXCLUDED_FILES = {
    'tools/superpowers-installation.json', 'tools/superpowers-source.json',
    'scripts/codex-superpowers', 'tests/test_superpowers_launcher.py',
}
EXCLUDED_SUFFIXES = ('.db', '.sqlite', '.sqlite3', '.pyc', '.pyo')


class ExportError(Exception):
    pass


def _scan_for_symlinks(root):
    for relative in (*ROOT_FILES, *SOURCE_DIRECTORIES):
        candidate = root
        for part in PurePosixPath(relative).parts:
            candidate = candidate / part
            candidate_relative = candidate.relative_to(root).as_posix()
            if candidate.is_symlink() and not _is_excluded(candidate_relative):
                raise ExportError(f'symlink source is not allowed: {relative}')
        if not candidate.exists() or not candidate.is_dir():
            continue
        for directory, names, files in os.walk(candidate, followlinks=False):
            base = Path(directory)
            for name in (*names, *files):
                item = base / name
                item_relative = item.relative_to(root).as_posix()
                if item.is_symlink() and not _is_excluded(item_relative):
                    raise ExportError(f'symlink source is not allowed: {item_relative}')


def _is_excluded(relative):
    parts = PurePosixPath(relative).parts
    if any(part in EXCLUDED_PARTS for part in parts):
        return True
    if relative in EXCLUDED_FILES:
        return True
    if any(part.startswith('.env') and part != '.env.example' for part in parts):
        return True
    if relative.endswith(EXCLUDED_SUFFIXES):
        return True
    if any(part.endswith('.db') or part.endswith('.sqlite') or part.endswith('.sqlite3') for part in parts):
        return True
    return False


def collect_files(root):
    _scan_for_symlinks(root)
    selected = set()
    for relative in ROOT_FILES:
        path = root / relative
        if path.exists() and path.is_file() and not _is_excluded(relative):
            selected.add(relative)
    for directory in SOURCE_DIRECTORIES:
        base = root / directory
        if not base.exists():
            continue
        if not base.is_dir():
            raise ExportError(f'allowed source directory is not a directory: {directory}')
        for item in base.rglob('*'):
            if item.is_file():
                relative = item.relative_to(root).as_posix()
                if not _is_excluded(relative):
                    selected.add(relative)
    return sorted(selected)


def verify_release(root, files):
    license_path = root / 'LICENSE'
    if not license_path.is_file() or license_path.stat().st_size == 0:
        raise ExportError('source release requires the original project LICENSE')
    if 'LICENSE' not in files:
        raise ExportError('source release requires the original project LICENSE')
    runtime = load_runtime(root)
    if not runtime.get('version'):
        raise ExportError('source release requires a valid VERSION file')
    build_id = runtime.get('build_id')
    if not build_id:
        raise ExportError('frontend build is missing or stale; run python3 scripts/build_frontend.py')
    page = (root / 'index.html').read_text(encoding='utf-8')
    if (f'name="ccswitch-build" content="{build_id}"' not in page
            or '<!-- APP_' in page
            or re.search(r'<link\b[^>]*\brel=["\']stylesheet', page, re.I)
            or re.search(r'<script\b[^>]*\bsrc=', page, re.I)):
        raise ExportError('frontend build is stale or depends on external assets')
    return build_id


def _archive_info(name, source, data):
    info = tarfile.TarInfo(name)
    info.size = len(data)
    info.mode = 0o755 if os.access(source, os.X_OK) else 0o644
    info.uid = info.gid = 0
    info.uname = info.gname = ''
    info.mtime = 0
    return info


def _safe_output_path(root, output):
    output = Path(os.path.abspath(Path(output).expanduser()))
    for candidate in (output, *output.parents):
        if candidate.is_symlink():
            raise ExportError('archive output path contains a symlink')
    if output == root or root in output.parents:
        relative_output = output.relative_to(root)
        if not relative_output.parts or relative_output.parts[0] != 'dist':
            raise ExportError('archive output inside the source tree must be under dist/')
    return output


def write_archive(root, output):
    files = collect_files(root)
    build_id = verify_release(root, files)
    output = _safe_output_path(root, output)
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(prefix='.source-export-', dir=output.parent, delete=False) as raw:
            temporary = Path(raw.name)
            with gzip.GzipFile(fileobj=raw, mode='wb', filename='', mtime=0, compresslevel=9) as compressed:
                with tarfile.open(fileobj=compressed, mode='w') as archive:
                    for relative in files:
                        source = root / relative
                        data = source.read_bytes()
                        archive.addfile(_archive_info(f'{PROJECT_SLUG}/{relative}', source, data), __import__('io').BytesIO(data))
        os.replace(temporary, output)
    except OSError as error:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
        raise ExportError('could not write source archive') from error
    return len(files), build_id


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT, help='project directory (default: script parent)')
    parser.add_argument('--output', type=Path, help=f'archive path (default: ROOT/dist/{ARCHIVE_FILENAME})')
    args = parser.parse_args()
    root = args.root.resolve()
    output = args.output or root / 'dist' / ARCHIVE_FILENAME
    try:
        count, build_id = write_archive(root, output)
    except (ExportError, OSError, ValueError, json.JSONDecodeError) as error:
        print(str(error), file=sys.stderr)
        return 1
    print(f'Source archive ready: {output} · {count} files · build {build_id}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
