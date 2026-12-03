"""Configuration diagnostics only use temporary files and allowlisted fields."""
import importlib
import json
from pathlib import Path
from unittest.mock import patch

import pytest

SOURCE = '''model="sample"
model_provider="custom"
model_reasoning_effort="high"
model_verbosity="low"
[model_providers.custom]
base_url="https://user:URL-SECRET@example.invalid:443/v1?key=QUERY-SECRET#FRAGMENT-SECRET"
wire_api="responses"
experimental_bearer_token="TOKEN-SECRET"
'''


def inspect(cfg, path, current=True):
    return importlib.import_module('codex_diagnostics').inspect_codex_config(cfg, path, current)


def test_diagnostics_match_and_hide_non_public_fields(tmp_path):
    path = tmp_path / 'secret-path.toml'
    path.write_text(SOURCE + '\n[http_headers]\nAuthorization="HEADER-SECRET"\n')
    cfg = {'config': SOURCE, 'auth': {'OPENAI_API_KEY': 'AUTH-SECRET'}}
    result = inspect(cfg, path)
    assert result['status'] == 'matched'
    assert result['file_status'] == result['saved_status'] == 'valid'
    assert result['session_status'] == 'unverified'
    assert len(result['fields']) == 6 and all(row['matches'] for row in result['fields'])
    address = next(row for row in result['fields'] if row['key'] == 'base_url')
    assert address['file'] == 'https://example.invalid:443/v1'
    encoded = json.dumps(result)
    assert 'SECRET' not in encoded and str(path) not in encoded
    assert 'http_headers' not in encoded and 'auth' not in encoded


@pytest.mark.parametrize('old,new,key', [
    ('model="sample"', 'model="other"', 'model'),
    ('model_reasoning_effort="high"', 'model_reasoning_effort="low"', 'reasoning_effort'),
    ('model_verbosity="low"', 'model_verbosity="high"', 'verbosity'),
    ('model_provider="custom"', 'model_provider="other"', 'provider_key'),
    ('example.invalid', 'other.invalid', 'base_url'),
    ('wire_api="responses"', 'wire_api="chat"', 'wire_api'),
    ('QUERY-SECRET', 'DIFFERENT-SECRET', 'base_url'),
])
def test_diagnostics_reports_field_differences_before_redaction(tmp_path, old, new, key):
    path = tmp_path / 'config.toml'
    path.write_text(SOURCE.replace(old, new))
    result = inspect({'config': SOURCE}, path)
    assert result['status'] == 'mismatch'
    assert any(row['key'] == key and not row['matches'] for row in result['fields'])


def test_inactive_provider_is_not_a_sync_failure(tmp_path):
    path = tmp_path / 'config.toml'
    path.write_text('model="different"')
    assert inspect({'config': SOURCE}, path, False)['status'] == 'inactive'


@pytest.mark.parametrize('text', ['model = "PARSER-SECRET', 'model=[]',
                                  'model_provider=[]', 'model_providers="INVALID-SECRET"',
                                  'model_provider="custom"\n[model_providers]\ncustom="INVALID-SECRET"',
                                  'model_provider="custom"\n[model_providers.custom]\nbase_url=[]'])
def test_invalid_toml_or_field_types_are_categorized(tmp_path, text):
    path = tmp_path / 'config.toml'
    path.write_text(text)
    result = inspect({'config': SOURCE}, path)
    assert result['file_status'] == 'invalid'
    assert result['status'] == 'unavailable'
    assert result['fields'] == []
    assert 'SECRET' not in json.dumps(result)
    result = inspect({'config': text}, path)
    assert result['saved_status'] == 'invalid'


def test_missing_denied_and_io_failures_are_distinct(tmp_path):
    path = tmp_path / 'missing.toml'
    assert inspect({'config': SOURCE}, path)['file_status'] == 'missing'
    for error, expected in [(PermissionError('PATH-SECRET'), 'denied'), (OSError('IO-SECRET'), 'unreadable')]:
        with patch.object(Path, 'read_text', side_effect=error):
            result = inspect({'config': SOURCE}, path)
        assert result['file_status'] == expected
        assert 'SECRET' not in json.dumps(result)


def test_one_file_read_and_profile_boolean_only(tmp_path):
    path = tmp_path / 'config.toml'
    with patch.object(Path, 'read_text', return_value=SOURCE + '\nprofile="PROFILE-SECRET"\n') as read:
        result = inspect({'config': SOURCE}, path)
    assert read.call_count == 1
    # The assignment above is within the provider table, so it is not a default root profile.
    assert result['profile_configured'] is False
    path.write_text('profile="PROFILE-SECRET"\n' + SOURCE)
    result = inspect({'config': SOURCE}, path)
    assert result['profile_configured'] is True
    assert 'PROFILE-SECRET' not in json.dumps(result)
