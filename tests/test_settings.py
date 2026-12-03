"""Portable settings use the active account and do not touch user data."""
from pathlib import Path

import pytest

from panel_settings import Settings


def test_defaults_follow_account_codex_home_path_and_xdg_state(tmp_path):
    home = tmp_path / 'account'
    xdg = tmp_path / 'xdg-state'
    settings = Settings.from_env({'HOME': str(home), 'XDG_STATE_HOME': str(xdg), 'PATH': ''})

    assert settings.cc == str(home / '.local/bin/cc-switch')
    assert settings.db == home / '.cc-switch/cc-switch.db'
    assert settings.codex_config == home / '.codex/config.toml'
    assert settings.backups == xdg / 'ccswitch-panel/backups'
    assert settings.public_origins == frozenset()
    assert not home.exists()
    assert not xdg.exists()


def test_codex_home_and_path_lookup_are_respected(tmp_path):
    home = tmp_path / 'account'
    codex_home = tmp_path / 'alternate-codex'
    binary_dir = tmp_path / 'bin'
    binary_dir.mkdir()
    binary = binary_dir / 'cc-switch'
    binary.write_text('#!/bin/sh\nexit 0\n')
    binary.chmod(0o755)

    settings = Settings.from_env({'HOME': str(home), 'CODEX_HOME': str(codex_home),
                                  'PATH': str(binary_dir)})

    assert settings.cc == str(binary)
    assert settings.codex_config == codex_home / 'config.toml'
    assert settings.backups == home / '.local/state/ccswitch-panel/backups'


def test_existing_environment_overrides_and_origins_are_preserved(tmp_path):
    settings = Settings.from_env({
        'HOME': str(tmp_path), 'PATH': '',
        'CC_SWITCH_BIN': str(tmp_path / 'custom-cli'),
        'CC_SWITCH_DB': str(tmp_path / 'existing.db'),
        'CC_SWITCH_CODEX_CONFIG': str(tmp_path / 'custom-config.toml'),
        'CC_SWITCH_BACKUPS': str(tmp_path / 'secure-backups'),
        'CC_SWITCH_PUBLIC_ORIGINS': 'https://panel.example, http://localhost:8080/',
    })

    assert settings.cc == str(tmp_path / 'custom-cli')
    assert settings.db == tmp_path / 'existing.db'
    assert settings.codex_config == tmp_path / 'custom-config.toml'
    assert settings.backups == tmp_path / 'secure-backups'
    assert settings.public_origins == frozenset({'https://panel.example', 'http://localhost:8080'})


def test_tilde_overrides_resolve_against_the_injected_service_home(tmp_path):
    home = tmp_path / 'service-account'
    settings = Settings.from_env({
        'HOME': str(home), 'PATH': '', 'CODEX_HOME': '~/codex-profile',
        'XDG_STATE_HOME': '~/state-root', 'CC_SWITCH_DB': '~/cc-switch/data.db',
        'CC_SWITCH_BACKUPS': '~/private/backups',
    })

    assert settings.codex_config == home / 'codex-profile/config.toml'
    assert settings.db == home / 'cc-switch/data.db'
    assert settings.backups == home / 'private/backups'


def test_origin_normalization_is_case_and_default_port_insensitive():
    settings = Settings.from_env({
        'HOME': '/tmp/ccswitch-test', 'PATH': '',
        'CC_SWITCH_PUBLIC_ORIGINS': 'HTTPS://Panel.Example:443/, http://[::1]:80',
    })

    assert settings.public_origins == frozenset({'https://panel.example', 'http://[::1]'})


@pytest.mark.parametrize('key,value', [
    ('CC_SWITCH_BIN', ''), ('CC_SWITCH_DB', 'relative.db'),
    ('CC_SWITCH_CODEX_CONFIG', '  '), ('CC_SWITCH_BACKUPS', ''),
    ('CODEX_HOME', ''), ('XDG_STATE_HOME', ' '),
    ('CC_SWITCH_PUBLIC_ORIGINS', 'https://ok.example,not-an-origin'),
    ('CC_SWITCH_PUBLIC_ORIGINS', 'https://user:password@panel.example'),
    ('CC_SWITCH_PUBLIC_ORIGINS', 'https://panel.example/path'),
    ('CC_SWITCH_PUBLIC_ORIGINS', 'https://panel.example:bad'),
    ('CC_SWITCH_PUBLIC_ORIGINS', 'https://panel.example:'),
    ('CC_SWITCH_PUBLIC_ORIGINS', 'https://bad host.example'),
])
def test_invalid_explicit_settings_fail_instead_of_falling_back(tmp_path, key, value):
    environment = {'HOME': str(tmp_path), 'PATH': '', key: value}
    with pytest.raises(ValueError, match=key):
        Settings.from_env(environment)
