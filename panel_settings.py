"""Environment-backed runtime settings with portable account-local defaults."""
from dataclasses import dataclass
import ipaddress
import os
from pathlib import Path
import re
import shutil
from urllib.parse import urlsplit


def _expand_path(value, home):
    if value == '~':
        return home
    if value.startswith('~/'):
        return home / value[2:]
    return Path(value)


def _absolute_path(environ, key, default, home):
    value = environ.get(key)
    if value is None:
        return Path(default).resolve()
    if not value.strip():
        raise ValueError(f'{key} must be a non-empty absolute path')
    path = _expand_path(value, home)
    if not path.is_absolute():
        raise ValueError(f'{key} must be an absolute path')
    return path.resolve()


def normalize_origin(value):
    """Return a canonical HTTP(S) origin or reject non-origin URL components."""
    value = value.strip()
    try:
        parsed = urlsplit(value.strip())
        hostname = parsed.hostname
        port = parsed.port
    except ValueError:
        raise ValueError('invalid origin') from None
    if (any(ord(char) <= 32 or ord(char) == 127 for char in value)
            or parsed.scheme.lower() not in {'http', 'https'} or not hostname
            or parsed.username is not None or parsed.password is not None
            or parsed.path not in {'', '/'} or parsed.query or parsed.fragment
            or parsed.netloc.endswith(':') or port == 0):
        raise ValueError('invalid origin')
    try:
        address = ipaddress.ip_address(hostname)
        host = f'[{address.compressed}]' if address.version == 6 else address.compressed
    except ValueError:
        try:
            host = hostname.encode('idna').decode('ascii').lower().rstrip('.')
        except UnicodeError:
            raise ValueError('invalid origin') from None
        labels = host.split('.')
        if not host or any(len(label) > 63 or not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]*[a-z0-9])?', label)
                           for label in labels):
            raise ValueError('invalid origin')
    scheme = parsed.scheme.lower()
    if port is not None and port != (443 if scheme == 'https' else 80):
        host = f'{host}:{port}'
    return f'{scheme}://{host}'


def _origins(value):
    if value is None or not value.strip():
        return frozenset()
    try:
        return frozenset(normalize_origin(candidate) for candidate in value.split(','))
    except ValueError:
        raise ValueError('CC_SWITCH_PUBLIC_ORIGINS contains an invalid origin') from None


@dataclass(frozen=True)
class Settings:
    cc: str
    db: Path
    backups: Path
    codex_config: Path
    codex_models_json: Path
    codex_model_ownership: Path
    public_origins: frozenset[str]

    @classmethod
    def from_env(cls, environ=None, home=None):
        """Resolve paths without creating directories or reading credentials."""
        values = dict(os.environ if environ is None else environ)
        account_home = Path(home if home is not None else values.get('HOME', Path.home()))
        if not account_home.is_absolute():
            raise ValueError('HOME must be an absolute path')
        account_home = account_home.resolve()

        executable = values.get('CC_SWITCH_BIN')
        if executable is None:
            executable = shutil.which('cc-switch', path=values.get('PATH')) or str(account_home / '.local/bin/cc-switch')
        elif not executable.strip() or not _expand_path(executable, account_home).is_absolute():
            raise ValueError('CC_SWITCH_BIN must be a non-empty absolute executable path')
        else:
            executable = str(_expand_path(executable, account_home).resolve())

        codex_home_value = values.get('CODEX_HOME')
        if codex_home_value is not None and not codex_home_value.strip():
            raise ValueError('CODEX_HOME must be a non-empty absolute path')
        codex_home = _expand_path(codex_home_value, account_home) if codex_home_value is not None else account_home / '.codex'
        if not codex_home.is_absolute():
            raise ValueError('CODEX_HOME must be an absolute path')
        codex_config_default = codex_home / 'config.toml'

        state_home_value = values.get('XDG_STATE_HOME')
        if state_home_value is not None and not state_home_value.strip():
            raise ValueError('XDG_STATE_HOME must be a non-empty absolute path')
        state_home = _expand_path(state_home_value, account_home) if state_home_value is not None else account_home / '.local/state'
        if not state_home.is_absolute():
            raise ValueError('XDG_STATE_HOME must be an absolute path')

        return cls(
            cc=executable,
            db=_absolute_path(values, 'CC_SWITCH_DB', account_home / '.cc-switch/cc-switch.db', account_home),
            backups=_absolute_path(values, 'CC_SWITCH_BACKUPS', state_home / 'ccswitch-panel/backups', account_home),
            codex_config=_absolute_path(values, 'CC_SWITCH_CODEX_CONFIG', codex_config_default, account_home),
            codex_models_json=_absolute_path(values, 'CC_SWITCH_CODEX_MODELS_JSON', codex_home / 'models.json', account_home),
            codex_model_ownership=_absolute_path(values, 'CC_SWITCH_CODEX_MODEL_OWNERSHIP', codex_home / 'ccswitch-model-ownership.json', account_home),
            public_origins=_origins(values.get('CC_SWITCH_PUBLIC_ORIGINS')),
        )
