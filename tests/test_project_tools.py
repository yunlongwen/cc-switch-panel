"""Developer diagnostics and source exports stay isolated from host data."""
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tarfile

from runtime_info import BUILD_SOURCES

ROOT = Path(__file__).resolve().parents[1]
EXPORT_FILES = (
    'AGENTS.md', 'VERSION', 'DESIGN.md', 'README.md', 'README_ZH.md', 'LICENSE', 'CONTRIBUTING.md', 'SECURITY.md',
    'THIRD_PARTY_NOTICES.md', 'CHANGELOG.md', '.gitignore', '.env.example',
    'requirements.txt', 'requirements-dev.txt', 'Makefile', 'app.py', 'runtime_info.py',
    'panel_settings.py', 'model_catalog.py', 'codex_diagnostics.py',
    'codex_connection_validation.py', 'skill_marketplace.py', 'runtime-build.json', 'index.html',
    'scripts/build_frontend.py',
)
EXPORT_DIRS = ('ui', 'static', 'tests', 'docs', 'deploy', '.github')


def copy_build_sources(target):
    for name in BUILD_SOURCES:
        source, destination = ROOT / name, target / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)


def make_doctor_project(target, *, include_database=True):
    copy_build_sources(target)
    scripts = target / 'scripts'
    scripts.mkdir(exist_ok=True)
    shutil.copyfile(ROOT / 'scripts/build_frontend.py', scripts / 'build_frontend.py')
    doctor = ROOT / 'scripts/doctor.py'
    if doctor.exists():
        shutil.copyfile(doctor, scripts / 'doctor.py')
    (target / 'home').mkdir()
    cli = target / 'cc-switch'
    cli.write_text('#!/bin/sh\ntouch "$DOCTOR_MARKER"\nexit 0\n')
    cli.chmod(0o755)
    db = target / 'state.db'
    if include_database:
        with sqlite3.connect(db) as connection:
            connection.execute('CREATE TABLE providers (name TEXT)')
    subprocess.run([sys.executable, str(scripts / 'build_frontend.py')], cwd=target,
                   check=True, capture_output=True, text=True)
    return cli, db


def doctor_environment(target, cli, db):
    return {
        **os.environ,
        'HOME': str(target / 'home'), 'PATH': '', 'CC_SWITCH_BIN': str(cli),
        'CC_SWITCH_DB': str(db), 'CODEX_HOME': str(target / 'codex'),
        'DOCTOR_MARKER': str(target / 'cli-was-run'),
    }


def run_doctor(target, cli, db):
    return subprocess.run([sys.executable, str(target / 'scripts/doctor.py')], cwd=target,
                          env=doctor_environment(target, cli, db), capture_output=True, text=True)


def test_doctor_checks_local_prerequisites_without_running_cli_or_touching_config(tmp_path):
    cli, db = make_doctor_project(tmp_path)
    result = run_doctor(tmp_path, cli, db)

    assert result.returncode == 0, result.stderr + result.stdout
    assert 'cc-switch: OK' in result.stdout
    assert 'database: OK' in result.stdout
    assert 'frontend build: OK' in result.stdout
    assert not (tmp_path / 'cli-was-run').exists()
    assert not (tmp_path / 'codex').exists()
    assert not (tmp_path / 'home/.local/state').exists()
    assert str(db) not in result.stdout


def test_doctor_reports_missing_database_without_creating_it(tmp_path):
    cli, db = make_doctor_project(tmp_path, include_database=False)
    result = run_doctor(tmp_path, cli, db)

    assert result.returncode == 1
    assert 'database: FAIL' in result.stdout
    assert not db.exists()
    assert not (tmp_path / 'cli-was-run').exists()


def test_doctor_sanitizes_corrupt_database_errors(tmp_path):
    cli, db = make_doctor_project(tmp_path, include_database=False)
    db.write_bytes(b'private-database-content-do-not-display')
    result = run_doctor(tmp_path, cli, db)

    assert result.returncode == 1
    assert 'database: FAIL' in result.stdout
    assert 'private-database-content-do-not-display' not in result.stdout + result.stderr
    assert 'Traceback' not in result.stderr


def test_doctor_rejects_external_frontend_assets_even_with_a_fresh_source_build(tmp_path):
    cli, db = make_doctor_project(tmp_path)
    page = tmp_path / 'index.html'
    page.write_text(page.read_text() + '<script src="static/app.js"></script>')

    result = run_doctor(tmp_path, cli, db)

    assert result.returncode == 1
    assert 'frontend build: FAIL' in result.stdout


def make_export_project(target):
    copy_build_sources(target)
    for name in EXPORT_FILES:
        if name in BUILD_SOURCES:
            continue
        source = ROOT / name
        destination = target / name
        if source.is_file():
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, destination)
        else:
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text('fixture source\n')
    for name in EXPORT_DIRS:
        source = ROOT / name
        destination = target / name
        destination.mkdir(parents=True, exist_ok=True)
        if source.is_dir():
            for item in source.rglob('*'):
                if item.is_symlink():
                    continue
                rel = item.relative_to(source)
                copy = destination / rel
                if item.is_dir():
                    copy.mkdir(parents=True, exist_ok=True)
                elif item.is_file():
                    copy.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(item, copy)
        if not any(destination.iterdir()):
            (destination / 'source.txt').write_text('fixture source\n')
    (target / 'LICENSE').write_text('Fixture project license, selected by fixture maintainer.\n')
    subprocess.run([sys.executable, str(target / 'scripts/build_frontend.py')], cwd=target,
                   check=True, capture_output=True, text=True)
    exporter = ROOT / 'scripts/export_source.py'
    if exporter.exists():
        shutil.copyfile(exporter, target / 'scripts/export_source.py')
    return target / 'scripts/export_source.py'


def run_export(script, root, output):
    return subprocess.run([sys.executable, str(script), '--root', str(root), '--output', str(output)],
                          cwd=root, capture_output=True, text=True)


def test_export_requires_project_license_even_if_vendor_has_its_own(tmp_path):
    script = make_export_project(tmp_path)
    (tmp_path / 'LICENSE').unlink()
    output = tmp_path / 'dist/archive.tar.gz'

    result = run_export(script, tmp_path, output)

    assert result.returncode == 1
    assert 'project LICENSE' in result.stderr
    assert 'Traceback' not in result.stderr
    assert not output.exists()


def test_export_rejects_symlink_source_before_creating_archive(tmp_path):
    script = make_export_project(tmp_path)
    outside = tmp_path.parent / 'outside-secret.txt'
    outside.write_text('host-private-data')
    (tmp_path / 'static/linked-secret.txt').symlink_to(outside)
    output = tmp_path / 'dist/archive.tar.gz'

    result = run_export(script, tmp_path, output)

    assert result.returncode == 1
    assert 'symlink' in result.stderr.lower()
    assert not output.exists()


def test_export_rejects_symlinked_ancestor_of_allowed_source(tmp_path):
    root = tmp_path / 'source'
    script = make_export_project(root)
    outside_docs = tmp_path / 'outside-docs'
    (root / 'docs').rename(outside_docs)
    (outside_docs / 'external-secret.txt').write_text('external-source-data')
    (root / 'docs').symlink_to(outside_docs, target_is_directory=True)
    output = root / 'dist/archive.tar.gz'

    result = run_export(script, root, output)

    assert result.returncode == 1
    assert 'symlink' in result.stderr.lower()
    assert not output.exists()


def test_export_excludes_local_vendor_agent_alias_symlink(tmp_path):
    script = make_export_project(tmp_path)
    alias = tmp_path / 'tools/superpowers/AGENTS.md'
    alias.parent.mkdir(parents=True)
    alias.symlink_to('CLAUDE.md')
    output = tmp_path / 'dist/archive.tar.gz'

    result = run_export(script, tmp_path, output)

    assert result.returncode == 0, result.stderr
    with tarfile.open(output, 'r:gz') as archive:
        names = set(archive.getnames())
    assert not any(name.startswith('cc-switch-panel/tools/superpowers/') for name in names)


def test_export_is_deterministic_and_excludes_local_state(tmp_path):
    script = make_export_project(tmp_path)
    (tmp_path / 'backups').mkdir()
    database_secret = 'database' + '-secret'
    auth_secret = 'auth' + '-secret'
    api_key_line = 'API_KEY=' + 'secret'
    (tmp_path / 'backups/private.db').write_bytes(database_secret.encode())
    (tmp_path / '.superpowers-codex').mkdir()
    (tmp_path / '.superpowers-codex/auth.json').write_text(auth_secret)
    (tmp_path / 'tools').mkdir()
    (tmp_path / 'tools/superpowers-installation.json').write_text('/root/.codex\n')
    (tmp_path / '.env.local').write_text(api_key_line + '\n')
    (tmp_path / 'tests/cache.pyc').write_bytes(b'bytecode')
    first, second = tmp_path / 'dist/one.tar.gz', tmp_path / 'dist/two.tar.gz'

    result = run_export(script, tmp_path, first)
    assert result.returncode == 0, result.stderr
    result = run_export(script, tmp_path, second)
    assert result.returncode == 0, result.stderr

    assert first.read_bytes() == second.read_bytes()
    with tarfile.open(first, 'r:gz') as archive:
        names = set(archive.getnames())
        text = '\n'.join(archive.extractfile(name).read().decode('utf-8', 'ignore')
                         for name in names if archive.getmember(name).isfile())
    assert 'cc-switch-panel/README.md' in names
    assert 'cc-switch-panel/README_ZH.md' in names
    assert 'cc-switch-panel/VERSION' in names
    assert 'cc-switch-panel/AGENTS.md' not in names
    assert not any(name.startswith('cc-switch-panel/tools/superpowers/') for name in names)
    assert 'cc-switch-panel/tools/superpowers-source.json' not in names
    assert 'cc-switch-panel/scripts/codex-superpowers' not in names
    assert 'cc-switch-panel/tests/test_superpowers_launcher.py' not in names
    assert not any(name.startswith('cc-switch-panel/docs/superpowers/') for name in names)
    assert 'cc-switch-panel/LICENSE' in names
    assert 'cc-switch-panel/.env.example' in names, 'the safe template belongs in source exports'
    assert not any(name.endswith(('private.db', 'auth.json', 'tools/superpowers-installation.json', '.env.local', 'cache.pyc')) for name in names)
    assert database_secret not in text
    assert auth_secret not in text
    assert api_key_line not in text


def test_export_requires_current_built_page(tmp_path):
    script = make_export_project(tmp_path)
    (tmp_path / 'static/app.css').write_text('/* stale source */\n')
    output = tmp_path / 'dist/archive.tar.gz'

    result = run_export(script, tmp_path, output)

    assert result.returncode == 1
    assert 'build' in result.stderr.lower()
    assert not output.exists()


def test_export_requires_valid_version(tmp_path):
    script = make_export_project(tmp_path)
    (tmp_path / 'VERSION').unlink()
    output = tmp_path / 'dist/archive.tar.gz'

    result = run_export(script, tmp_path, output)

    assert result.returncode == 1
    assert 'VERSION' in result.stderr
    assert not output.exists()


def test_export_reports_invalid_utf8_page_without_traceback(tmp_path):
    script = make_export_project(tmp_path)
    (tmp_path / 'index.html').write_bytes(b'\xff')
    output = tmp_path / 'dist/archive.tar.gz'

    result = run_export(script, tmp_path, output)

    assert result.returncode == 1
    assert 'Traceback' not in result.stderr
    assert not output.exists()


def test_export_refuses_to_overwrite_sensitive_in_tree_file(tmp_path):
    script = make_export_project(tmp_path)
    protected = tmp_path / '.env.local'
    protected.write_bytes(b'API_KEY=keep-this')

    result = run_export(script, tmp_path, protected)

    assert result.returncode == 1
    assert 'dist' in result.stderr.lower()
    assert protected.read_bytes() == b'API_KEY=keep-this'


def test_export_rejects_symlink_output_without_replacing_target_or_link(tmp_path):
    root = tmp_path / 'source'
    script = make_export_project(root)
    target = tmp_path / 'existing-archive.tar.gz'
    target.write_bytes(b'keep this destination')
    output = root / 'dist/source.tar.gz'
    output.parent.mkdir()
    output.symlink_to(target)

    result = run_export(script, root, output)

    assert result.returncode == 1
    assert 'symlink' in result.stderr.lower()
    assert output.is_symlink()
    assert target.read_bytes() == b'keep this destination'


def test_export_rejects_symlinked_output_directory(tmp_path):
    root = tmp_path / 'source'
    script = make_export_project(root)
    outside = tmp_path / 'outside'
    outside.mkdir()
    (root / 'dist').symlink_to(outside, target_is_directory=True)
    output = root / 'dist/source.tar.gz'

    result = run_export(script, root, output)

    assert result.returncode == 1
    assert 'symlink' in result.stderr.lower()
    assert not (outside / 'source.tar.gz').exists()


def test_exported_archive_imports_backend_and_rebuilds_frontend(tmp_path):
    archive_path = tmp_path / 'archives/source.tar.gz'
    result = run_export(ROOT / 'scripts/export_source.py', ROOT, archive_path)
    assert result.returncode == 0, result.stderr

    extracted = tmp_path / 'extracted'
    extracted.mkdir()
    with tarfile.open(archive_path, 'r:gz') as archive:
        archive.extractall(extracted, filter='data')
    project = extracted / 'cc-switch-panel'
    home = tmp_path / 'home'
    home.mkdir()
    env = {'HOME': str(home), 'CODEX_HOME': str(home / '.codex'), 'PATH': os.environ['PATH'],
           'PYTEST_DISABLE_PLUGIN_AUTOLOAD': '1'}
    result = subprocess.run([sys.executable, '-c', 'import app; assert app.RUNTIME_INFO["build_id"]'],
                            cwd=project, env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert (project / 'README_ZH.md').read_bytes() == (ROOT / 'README_ZH.md').read_bytes()
    subprocess.run([sys.executable, 'scripts/build_frontend.py'], cwd=project, check=True,
                   capture_output=True, text=True, env=env)
    result = subprocess.run([sys.executable, '-m', 'pytest', '-q', 'tests/test_ui_bundle.py'],
                            cwd=project, capture_output=True, text=True, env=env)

    assert result.returncode == 0, result.stdout + result.stderr
