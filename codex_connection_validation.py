"""Bounded, redacted upstream checks for Codex connection drafts."""
from dataclasses import dataclass
import hashlib
import hmac
import json
import ipaddress
import secrets
import socket
import time
from urllib.parse import urlsplit, urlunsplit

import httpx

MAX_RESPONSE_BYTES = 1024 * 1024
REQUEST_TIMEOUT = 12
PROTOCOLS = {'responses', 'chat', 'anthropic'}


class ValidationError(Exception):
    def __init__(self, category, status=None, detail=None):
        self.category = category
        self.status = status
        self.detail = detail
        super().__init__(category)


def _body_snippet(body, limit=200):
    """上游响应体摘要,用于把真实失败原因透传到面板界面。"""
    try:
        text = (body or b'').decode('utf-8', 'replace').strip()
    except Exception:
        return None
    return text[:limit] or None


def validate_url(value):
    if not isinstance(value, str) or not value or any(ord(char) < 32 or ord(char) == 127 for char in value):
        raise ValidationError('invalid_url')
    try:
        parsed = urlsplit(value)
        if parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username is not None or parsed.password is not None:
            raise ValueError
        if parsed.query or parsed.fragment:
            raise ValueError
        port = parsed.port or (443 if parsed.scheme == 'https' else 80)
        try:
            addresses = [ipaddress.ip_address(parsed.hostname)]
        except ValueError:
            if parsed.hostname.lower() in {'localhost', 'metadata.google.internal'} or parsed.hostname.lower().endswith(('.localhost', '.local', '.internal')):
                raise ValueError
            addresses = [ipaddress.ip_address(item[4][0]) for item in socket.getaddrinfo(parsed.hostname, port, type=socket.SOCK_STREAM)]
        if not addresses or any(not address.is_global for address in addresses):
            raise ValueError
    except (ValueError, socket.gaierror):
        raise ValidationError('invalid_url') from None
    return urlunsplit((parsed.scheme, parsed.netloc, parsed.path.rstrip('/'), '', ''))


def pinned_request_target(value):
    """Resolve once, reject non-public answers, then use that address for TCP."""
    parsed = urlsplit(value)
    port = parsed.port or (443 if parsed.scheme == 'https' else 80)
    hostname = parsed.hostname.encode('idna').decode('ascii')
    try:
        addresses = [ipaddress.ip_address(item[4][0]) for item in socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)]
    except (OSError, ValueError):
        raise ValidationError('network_error') from None
    if not addresses or any(not address.is_global for address in addresses):
        raise ValidationError('invalid_url')
    address = addresses[0]
    ip_host = f'[{address.compressed}]' if address.version == 6 else address.compressed
    original_host = f'[{hostname}]' if ':' in hostname else hostname
    host_header = original_host + (f':{parsed.port}' if parsed.port else '')
    target = urlunsplit((parsed.scheme, ip_host + (f':{port}' if parsed.port else ''), parsed.path, '', ''))
    extensions = {'sni_hostname': hostname.encode('ascii')} if parsed.scheme == 'https' else {}
    return target, {'host': host_header}, extensions


def _protocol(wire_api):
    if wire_api not in PROTOCOLS:
        raise ValidationError('unsupported_protocol')
    return wire_api


def _headers(api_key, wire_api):
    if not isinstance(api_key, str) or any(ord(char) < 32 or ord(char) == 127 for char in api_key):
        raise ValidationError('invalid_credentials')
    if wire_api == 'anthropic':
        return {'x-api-key': api_key, 'anthropic-version': '2023-06-01', 'content-type': 'application/json'}
    return {'authorization': 'Bearer ' + api_key, 'content-type': 'application/json'}


@dataclass
class HttpResponse:
    status_code: int
    headers: dict
    body: bytes

    def iter_bytes(self):
        yield self.body


class HttpTransport:
    def request(self, method, url, headers, body, timeout, follow_redirects):
        try:
            pinned_url, host_header, extensions = pinned_request_target(url)
            request_headers = {**headers, **host_header}
            with httpx.Client(timeout=timeout, follow_redirects=follow_redirects, trust_env=False) as client:
                request = client.build_request(method, pinned_url, headers=request_headers, content=body, extensions=extensions)
                response = client.send(request, stream=True)
                try:
                    chunks, size = [], 0
                    for chunk in response.iter_bytes():
                        size += len(chunk)
                        if size > MAX_RESPONSE_BYTES:
                            raise ValidationError('response_too_large', response.status_code)
                        chunks.append(chunk)
                    return HttpResponse(response.status_code, dict(response.headers), b''.join(chunks))
                finally:
                    response.close()
        except ValidationError:
            raise
        except httpx.TimeoutException:
            raise ValidationError('timeout') from None
        except httpx.HTTPError:
            raise ValidationError('network_error') from None


def _read_response(response):
    chunks, size = [], 0
    try:
        for chunk in response.iter_bytes():
            size += len(chunk)
            if size > MAX_RESPONSE_BYTES:
                raise ValidationError('response_too_large', response.status_code)
            chunks.append(chunk)
        payload = b''.join(chunks)
        value = json.loads(payload)
    except ValidationError:
        raise
    except Exception:
        raise ValidationError('invalid_response', response.status_code) from None
    if not isinstance(value, dict) or value.get('error') is not None:
        # 智谱等网关的成功响应带 "error": null 字段,仅把非空 error 视为失败
        raise ValidationError('upstream_error', response.status_code, _body_snippet(response.body))
    if response.status_code < 200 or response.status_code >= 300:
        raise ValidationError('upstream_error', response.status_code, _body_snippet(response.body))
    return value


def _request(method, url, api_key, wire_api, payload, transport=None):
    wire_api = _protocol(wire_api)
    headers = _headers(api_key, wire_api)
    if payload is not None and wire_api == 'anthropic':
        payload.setdefault('max_tokens', 1)
    try:
        response = (transport or HttpTransport()).request(method, url, headers, json.dumps(payload).encode() if payload is not None else None,
                                                          REQUEST_TIMEOUT, False)
    except ValidationError:
        raise
    except Exception:
        raise ValidationError('network_error') from None
    if response.status_code < 200 or response.status_code >= 300:
        raise ValidationError('upstream_error', response.status_code, _body_snippet(response.body))
    return _read_response(response)


def fetch_models(base_url, api_key, wire_api, transport=None):
    base = validate_url(base_url)
    wire_api = _protocol(wire_api)
    response = (transport or HttpTransport()).request('GET', base + '/models', _headers(api_key, wire_api), None,
                                                       REQUEST_TIMEOUT, False)
    value = _read_response(response)
    value = _read_response(response)
    data = value.get('data')
    if not isinstance(data, list) and isinstance(value.get('models'), list):
        data = value.get('models')  # 智谱 /api/v1 返回 {"models": [...]}
    if not isinstance(data, list):
        raise ValidationError('invalid_response', response.status_code, _body_snippet(response.body))
    models = []
    for entry in data:
        if isinstance(entry, dict):
            mid = entry.get('id')
            if not isinstance(mid, str):
                mid = entry.get('slug')  # 智谱 /api/v1 模型条目用 slug 而非 id
            if isinstance(mid, str) and mid.strip() and mid not in models:
                models.append(mid)
    return models


def probe_model(base_url, api_key, wire_api, model, transport=None):
    base = validate_url(base_url)
    wire_api = _protocol(wire_api)
    if not isinstance(model, str) or not model.strip() or any(ord(char) < 32 for char in model):
        raise ValidationError('invalid_model')
    if wire_api == 'responses':
        path, payload = '/responses', {'model': model, 'input': 'Reply with OK.'}
    elif wire_api == 'chat':
        path, payload = '/chat/completions', {'model': model, 'messages': [{'role': 'user', 'content': 'Reply with OK.'}], 'stream': False, 'max_tokens': 1}
    else:
        path, payload = '/messages', {'model': model, 'messages': [{'role': 'user', 'content': 'Reply with OK.'}]}
    started = time.monotonic()
    result = _request('POST', base + path, api_key, wire_api, payload, transport)
    if wire_api == 'responses':
        valid_response = isinstance(result.get('id'), str) and isinstance(result.get('output'), list)
    elif wire_api == 'chat':
        valid_response = isinstance(result.get('id'), str) and isinstance(result.get('choices'), list)
    else:
        valid_response = isinstance(result.get('id'), str) and isinstance(result.get('content'), list)
    if not valid_response:
        raise ValidationError('invalid_response', None,
                              _body_snippet(json.dumps(result, ensure_ascii=False).encode()))
    return {'ok': True, 'elapsed_ms': max(0, round((time.monotonic() - started) * 1000))}


class ValidationReceipts:
    def __init__(self, ttl_seconds=180):
        self.ttl_seconds = ttl_seconds
        self._secret = secrets.token_bytes(32)
        self._items = {}

    def _binding(self, base_url, api_key, wire_api, model):
        material = '\0'.join((base_url, api_key, wire_api, model)).encode()
        return hmac.new(self._secret, material, hashlib.sha256).hexdigest()

    def issue(self, base_url, api_key, wire_api, model):
        token = secrets.token_urlsafe(32)
        self._items[token] = (time.monotonic() + self.ttl_seconds, self._binding(base_url, api_key, wire_api, model))
        return token

    def consume(self, token, base_url, api_key, wire_api, model):
        item = self._items.pop(token, None)
        if item is None or item[0] < time.monotonic():
            return False
        return hmac.compare_digest(item[1], self._binding(base_url, api_key, wire_api, model))

    def valid(self, token, base_url, api_key, wire_api, model):
        item = self._items.get(token)
        return bool(item and item[0] >= time.monotonic() and
                    hmac.compare_digest(item[1], self._binding(base_url, api_key, wire_api, model)))

    def consume_validated(self, token):
        return self._items.pop(token, None) is not None


class ModelDirectories:
    """Keep upstream model IDs in memory and bind them to the tested connection draft."""
    def __init__(self, ttl_seconds=600):
        self.ttl_seconds = ttl_seconds
        self._secret = secrets.token_bytes(32)
        self._items = {}

    def _binding(self, base_url, api_key, wire_api):
        material = '\0'.join((base_url, api_key, wire_api)).encode()
        return hmac.new(self._secret, material, hashlib.sha256).hexdigest()

    def put(self, base_url, api_key, wire_api, models):
        self._items[self._binding(base_url, api_key, wire_api)] = (
            time.monotonic() + self.ttl_seconds, tuple(models))

    def get(self, base_url, api_key, wire_api):
        binding = self._binding(base_url, api_key, wire_api)
        item = self._items.get(binding)
        if item is None or item[0] < time.monotonic():
            self._items.pop(binding, None)
            return []
        return list(item[1])
