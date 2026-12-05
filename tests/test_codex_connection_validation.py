import pytest
import socket

import codex_connection_validation as validation


@pytest.fixture(autouse=True)
def resolve_test_hosts_to_public_ip(monkeypatch):
    monkeypatch.setattr(validation.socket, 'getaddrinfo', lambda host, port, **kwargs: [
        (socket.AF_INET, socket.SOCK_STREAM, 6, '', ('93.184.216.34', port))])


class Response:
    def __init__(self, status=200, body=b'{"data":[{"id":"model-a"}]}', headers=None):
        self.status_code = status
        self.headers = headers or {'content-type': 'application/json'}
        self.body = body

    def iter_bytes(self):
        yield self.body


class Transport:
    def __init__(self, response=None):
        self.response = response or Response()
        self.calls = []

    def request(self, method, url, headers, body, timeout, follow_redirects):
        self.calls.append((method, url, headers, body, timeout, follow_redirects))
        return self.response


@pytest.mark.parametrize(('wire_api', 'endpoint', 'auth_header'), [
    ('responses', '/responses', 'Bearer secret'),
    ('chat', '/chat/completions', 'Bearer secret'),
    ('anthropic', '/messages', 'x-api-key'),
])
def test_model_probe_builds_protocol_specific_safe_request(wire_api, endpoint, auth_header):
    bodies = {
        'responses': b'{"id":"r","output":[{"content":[{"text":"ok"}]}]}',
        'chat': b'{"id":"r","choices":[{"message":{"content":"ok"}}]}',
        'anthropic': b'{"id":"r","content":[{"type":"text","text":"ok"}]}',
    }
    transport = Transport(Response(body=bodies[wire_api]))
    result = validation.probe_model('https://api.example/v1', 'secret', wire_api, 'model-a', transport=transport)
    method, url, headers, body, timeout, redirects = transport.calls[0]
    assert result['ok'] is True
    assert method == 'POST' and url.endswith(endpoint)
    if wire_api == 'anthropic':
        assert headers.get(auth_header) == 'secret'
    else:
        assert headers.get('authorization') == auth_header
    assert body and b'model-a' in body
    assert timeout <= 15 and redirects is False


def test_probe_rejects_success_status_with_wrong_protocol_body():
    transport = Transport(Response(body=b'{"ok":true}'))
    with pytest.raises(validation.ValidationError, match='invalid_response'):
        validation.probe_model('https://api.example/v1', 'secret', 'chat', 'model-a', transport=transport)


@pytest.mark.parametrize('url', [
    'file:///etc/passwd', 'https://u:p@example.com/v1',
    'https://example.com/v1?token=secret', 'https://example.com/v1#part',
    'https://example.com/\nnext', 'http://127.0.0.1:9820/api/runtime',
])
def test_rejects_unsafe_urls_before_transport(url):
    transport = Transport()
    with pytest.raises(validation.ValidationError):
        validation.fetch_models(url, 'secret', 'responses', transport=transport)
    assert transport.calls == []


def test_rejects_hosts_that_resolve_to_private_addresses(monkeypatch):
    monkeypatch.setattr(validation.socket, 'getaddrinfo', lambda *args, **kwargs: [
        (socket.AF_INET, socket.SOCK_STREAM, 6, '', ('10.0.0.5', 443))])
    with pytest.raises(validation.ValidationError, match='invalid_url'):
        validation.validate_url('https://public-looking.example/v1')


def test_request_target_pins_checked_ip_and_preserves_host_and_tls_name(monkeypatch):
    monkeypatch.setattr(validation.socket, 'getaddrinfo', lambda *args, **kwargs: [
        (socket.AF_INET, socket.SOCK_STREAM, 6, '', ('93.184.216.34', 443))])
    url, headers, extensions = validation.pinned_request_target('https://api.example/v1/models')
    assert url == 'https://93.184.216.34/v1/models'
    assert headers['host'] == 'api.example'
    assert extensions == {'sni_hostname': b'api.example'}


def test_model_discovery_returns_only_real_unique_ids():
    transport = Transport(Response(body=b'{"data":[{"id":"a"},{"id":"a"},{"id":" "},{"id":7}]}'))
    assert validation.fetch_models('https://api.example/v1', 'secret', 'chat', transport=transport) == ['a']


@pytest.mark.parametrize('response', [
    Response(status=302, body=b'go'), Response(status=401, body=b'key=secret'),
    Response(body=b'not json'), Response(body=b'{"error":{"message":"secret"}}'),
    Response(body=b'x' * (validation.MAX_RESPONSE_BYTES + 1)),
])
def test_failures_are_classified_without_upstream_content(response):
    transport = Transport(response)
    with pytest.raises(validation.ValidationError) as caught:
        validation.fetch_models('https://api.example/v1', 'secret', 'responses', transport=transport)
    assert 'secret' not in str(caught.value)
    assert 'key=' not in str(caught.value)


def test_receipt_is_bound_to_sensitive_fields_expires_and_is_consumed_once(monkeypatch):
    receipts = validation.ValidationReceipts(ttl_seconds=30)
    now = [100]
    monkeypatch.setattr(validation.time, 'monotonic', lambda: now[0])
    receipt = receipts.issue('https://api.example/v1', 'secret', 'responses', 'm')
    assert receipts.valid(receipt, 'https://api.example/v1', 'secret', 'responses', 'm')
    assert receipts.consume(receipt, 'https://api.example/v1', 'secret', 'responses', 'm')
    assert not receipts.consume(receipt, 'https://api.example/v1', 'secret', 'responses', 'm')
    receipt = receipts.issue('https://api.example/v1', 'secret', 'responses', 'm')
    assert not receipts.consume(receipt, 'https://api.example/v1', 'other', 'responses', 'm')
    now[0] += 31
    assert not receipts.consume(receipt, 'https://api.example/v1', 'secret', 'responses', 'm')


def test_read_response_accepts_null_error_field():
    """智谱成功响应带 "error": null,不得视为失败。"""
    body = b'{"error":null,"id":"resp_1","output":[{"content":[{"text":"OK"}]}]}'
    value = validation._read_response(Response(body=body))
    assert value['id'] == 'resp_1'


def test_read_response_upstream_error_includes_body_snippet():
    with pytest.raises(validation.ValidationError) as excinfo:
        validation._read_response(Response(status=401, body='{"code":401,"msg":"令牌已过期或验证不正确"}'.encode('utf-8')))
    assert excinfo.value.category == 'upstream_error'
    assert excinfo.value.status == 401
    assert '令牌已过期' in (excinfo.value.detail or '')


def test_fetch_models_parses_zhipu_models_shape_with_slug_entries():
    body = b'{"models":[{"slug":"glm-5.4","display_name":"glm-5.4"},{"slug":"glm-5-turbo","display_name":"glm-5-turbo"}]}'
    models = validation.fetch_models('https://open.bigmodel.cn/api/v1', 'secret', 'responses',
                                     transport=Transport(Response(body=body)))
    assert models == ['glm-5.4', 'glm-5-turbo']


def test_fetch_models_still_parses_openai_data_shape():
    models = validation.fetch_models('https://api.example/v1', 'secret', 'responses',
                                     transport=Transport())
    assert models == ['model-a']


def test_probe_model_accepts_zhipu_success_with_null_error():
    body = b'{"error":null,"id":"resp_9","output":[{"content":[{"text":"OK"}]}]}'
    transport = Transport(Response(body=body))
    result = validation.probe_model('https://open.bigmodel.cn/api/v1', 'secret', 'responses', 'glm-5.4',
                                    transport=transport)
    assert result['ok'] is True


def test_probe_model_upstream_error_carries_snippet():
    transport = Transport(Response(status=401, body='{"code":401,"msg":"令牌已过期或验证不正确"}'.encode('utf-8')))
    with pytest.raises(validation.ValidationError) as excinfo:
        validation.probe_model('https://open.bigmodel.cn/api/v1', 'bad-key', 'responses', 'glm-5.4',
                               transport=transport)
    assert excinfo.value.category == 'upstream_error'
    assert excinfo.value.status == 401
    assert '令牌已过期' in (excinfo.value.detail or '')
