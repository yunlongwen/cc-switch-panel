import pytest

import app as panel


@pytest.mark.parametrize(('path', 'scope'), [
    (('skills', 'list'), 'read_only'),
    (('skills', 'install'), 'shared'),
    (('skills', 'update'), 'shared'),
    (('skills', 'enable'), 'agent'),
    (('skills', 'storage-location'), 'unknown'),
    (('mcp', 'delete'), 'shared'),
    (('prompts', 'activate'), 'agent'),
    (('provider', 'switch'), 'agent'),
    (('config', 'import'), 'shared'),
    (('settings', 'language'), 'unknown'),
    (('daemon', 'start'), 'shared'),
    (('deeplink',), 'agent'),
])
def test_command_scope_classification(path, scope):
    assert panel.command_scope(path)[0] == scope


def test_command_scope_summary_and_unknown_fallback():
    assert panel.command_scope(('provider', 'switch'))[1] == '仅影响当前 Agent'
    assert panel.command_scope(('not-a-group', 'x')) == (
        'unknown', '无法确定影响范围，请核对 CLI 原生帮助')
