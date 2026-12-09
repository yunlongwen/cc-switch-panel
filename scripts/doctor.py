#!/usr/bin/env python3
"""Read-only checks for a local CC Switch Panel installation."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from panel_settings import Settings
from runtime_info import load_runtime


def check_cli(path):
    candidate = Path(path)
    if not candidate.is_absolute():
        candidate = Path(shutil.which(path) or '')
    return candidate.is_file() and os.access(candidate, os.X_OK)


def check_database(path):
    target = Path(path)
    if not target.is_file():
        return False
    try:
        connection = sqlite3.connect(f'{target.resolve().as_uri()}?mode=ro', uri=True, timeout=3)
        try:
            result = connection.execute('PRAGMA quick_check').fetchone()
        finally:
            connection.close()
        return result == ('ok',)
    except (OSError, sqlite3.Error, ValueError):
        return False


def check_frontend(root):
    runtime = load_runtime(root)
    build_id = runtime.get('build_id')
    version = runtime.get('version')
    if not build_id or not version:
        return False
    try:
        page = (root / 'index.html').read_text(encoding='utf-8')
        manifest = json.loads((root / 'runtime-build.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return False
    return (
        manifest == {'build_id': build_id, 'version': version}
        and f'name="ccswitch-build" content="{build_id}"' in page
        and f'<meta name="ccswitch-version" content="{version}">' in page
        and '<!-- APP_' not in page
        and not re.search(r'<link\b[^>]*\brel=["\']stylesheet', page, re.I)
        and not re.search(r'<script\b[^>]*\bsrc=', page, re.I)
    )


def run(root=ROOT):
    try:
        settings = Settings.from_env()
    except ValueError as error:
        print(f'configuration: FAIL ({error})')
        return 1

    checks = (
        ('cc-switch', check_cli(settings.cc)),
        ('database', check_database(settings.db)),
        ('frontend build', check_frontend(root)),
    )
    for label, ok in checks:
        print(f'{label}: {"OK" if ok else "FAIL"}')
    return 0 if all(ok for _, ok in checks) else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT, help='project directory (default: script parent)')
    args = parser.parse_args()
    return run(args.root.resolve())


if __name__ == '__main__':
    raise SystemExit(main())
