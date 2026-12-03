"""Read-only, public-field comparison. Never returns raw TOML or parse errors."""
import tomllib
from urllib.parse import urlsplit, urlunsplit

KEYS = ('model', 'reasoning_effort', 'verbosity', 'provider_key', 'base_url', 'wire_api')


def _fields(text):
    doc = tomllib.loads(text)
    provider = doc.get('model_provider', '')
    if not isinstance(provider, str):
        raise ValueError('invalid scalar')
    providers = doc.get('model_providers', {})
    if not isinstance(providers, dict):
        raise ValueError('invalid providers')
    route = providers.get(provider, {})
    if not isinstance(route, dict):
        raise ValueError('invalid provider')
    fields = {'model': doc.get('model', ''), 'reasoning_effort': doc.get('model_reasoning_effort', ''),
              'verbosity': doc.get('model_verbosity', ''), 'provider_key': provider,
              'base_url': route.get('base_url', doc.get('openai_base_url', '')),
              'wire_api': route.get('wire_api', '')}
    if not all(isinstance(value, str) for value in fields.values()):
        raise ValueError('invalid scalar')
    return fields, isinstance(doc.get('profile'), str) and bool(doc['profile'].strip())


def public_url(value):
    if not value:
        return ''
    try:
        url = urlsplit(value)
        if url.scheme not in ('http', 'https') or not url.hostname:
            return '地址格式无效'
        host = f'[{url.hostname}]' if ':' in url.hostname else url.hostname
        if url.port is not None:
            host += f':{url.port}'
        return urlunsplit((url.scheme, host, url.path, '', ''))
    except ValueError:
        return '地址格式无效'


def inspect_codex_config(cfg, config_path, is_current):
    result = {'status': 'unavailable', 'file_status': 'unreadable', 'saved_status': 'invalid',
              'fields': [], 'profile_configured': False, 'session_status': 'unverified'}
    saved = live = None
    try:
        saved, _ = _fields(cfg.get('config') or '')
        result['saved_status'] = 'valid'
    except (ValueError, TypeError, AttributeError):
        pass
    try:
        # Read once so comparisons and the profile hint refer to the same snapshot.
        text = config_path.read_text(encoding='utf-8')
        live, result['profile_configured'] = _fields(text)
        result['file_status'] = 'valid'
    except FileNotFoundError:
        result['file_status'] = 'missing'
    except PermissionError:
        result['file_status'] = 'denied'
    except (ValueError, TypeError, UnicodeError):
        result['file_status'] = 'invalid'
    except OSError:
        pass
    if saved is not None and live is not None:
        result['fields'] = [
            {'key': key, 'saved': public_url(saved[key]) if key == 'base_url' else saved[key],
             'file': public_url(live[key]) if key == 'base_url' else live[key],
             'matches': saved[key] == live[key]} for key in KEYS]
        result['status'] = 'matched' if all(row['matches'] for row in result['fields']) else 'mismatch'
    if not is_current:
        result['status'] = 'inactive'
    return result
