import json
import pytest

import models_json_manager as mgr


def test_merge_adds_minimal_entries_and_records_ownership(tmp_path):
    models = tmp_path / 'models.json'
    own = tmp_path / 'ownership.json'
    result = mgr.merge_provider(models, own, 'glm', ['glm-5.4', 'glm-5-turbo'])
    data = json.loads(models.read_text())
    assert result['added'] == ['glm-5.4', 'glm-5-turbo']
    assert result['total'] == 2
    slugs = [e['slug'] for e in data['models']]
    assert slugs == ['glm-5.4', 'glm-5-turbo']
    entry = data['models'][0]
    assert entry['visibility'] == 'list'
    assert entry['shell_type'] == 'shell_command'
    assert set(json.loads(own.read_text())['glm']) == {'glm-5.4', 'glm-5-turbo'}


def test_merge_is_idempotent_and_keeps_foreign_entries(tmp_path):
    models = tmp_path / 'models.json'
    own = tmp_path / 'ownership.json'
    models.write_text(json.dumps({'models': [
        {'slug': 'hand-added', 'display_name': '手工添加', 'visibility': 'list'},
    ]}), encoding='utf-8')
    mgr.merge_provider(models, own, 'glm', ['glm-5.4'])
    first = json.loads(models.read_text())
    assert [e['slug'] for e in first['models']] == ['hand-added', 'glm-5.4']
    # 手工条目的元数据不能被动过
    assert first['models'][0]['display_name'] == '手工添加'
    # 重复合并不新增
    result = mgr.merge_provider(models, own, 'glm', ['glm-5.4'])
    assert result['added'] == []
    assert len(json.loads(models.read_text())['models']) == 2


def test_merge_with_metadata_overrides_template(tmp_path):
    models = tmp_path / 'models.json'
    own = tmp_path / 'ownership.json'
    meta = {'slug': 'glm-5.4', 'context_window': 1048576, 'description': 'Flagship'}
    mgr.merge_provider(models, own, 'glm', ['glm-5.4'], metadata_by_slug={'glm-5.4': meta})
    entry = json.loads(models.read_text())['models'][0]
    assert entry['context_window'] == 1048576
    assert entry['description'] == 'Flagship'
    assert entry['slug'] == 'glm-5.4'


def test_remove_provider_deletes_sole_owned_and_keeps_shared(tmp_path):
    models = tmp_path / 'models.json'
    own = tmp_path / 'ownership.json'
    mgr.merge_provider(models, own, 'glm', ['glm-5.4', 'glm-5-turbo'])
    mgr.merge_provider(models, own, 'minimax', ['minimax-m2', 'glm-5.4'])  # glm-5.4 共享
    result = mgr.remove_provider(models, own, 'minimax')
    assert result['removed'] == ['minimax-m2']
    data = json.loads(models.read_text())
    slugs = [e['slug'] for e in data['models']]
    assert slugs == ['glm-5.4', 'glm-5-turbo']
    assert 'minimax' not in json.loads(own.read_text())


def test_remove_provider_without_ownership_is_noop(tmp_path):
    models = tmp_path / 'models.json'
    own = tmp_path / 'ownership.json'
    models.write_text(json.dumps({'models': [{'slug': 'hand-added'}]}), encoding='utf-8')
    result = mgr.remove_provider(models, own, 'never-synced')
    assert result['removed'] == []
    assert [e['slug'] for e in json.loads(models.read_text())['models']] == ['hand-added']


def test_corrupted_models_file_is_rebuilt(tmp_path):
    models = tmp_path / 'models.json'
    own = tmp_path / 'ownership.json'
    models.write_text('{ 这不是 JSON', encoding='utf-8')
    mgr.merge_provider(models, own, 'glm', ['glm-5.4'])
    data = json.loads(models.read_text())
    assert [e['slug'] for e in data['models']] == ['glm-5.4']


def test_push_and_delete_preserve_manual_collisions_and_catalog_fields(tmp_path):
    models, own = tmp_path / 'models.json', tmp_path / 'ownership.json'
    original = {'revision': {'external': 4}, 'models': [{'slug': 'shared', 'custom': True}]}
    models.write_text(json.dumps(original))
    mgr.merge_provider(models, own, 'first', ['shared', 'new'])
    mgr.merge_provider(models, own, 'second', ['shared', 'new'])
    assert mgr.remove_provider(models, own, 'first')['removed'] == []
    assert mgr.remove_provider(models, own, 'second')['removed'] == ['new']
    assert json.loads(models.read_text()) == original


def test_legacy_claims_remain_ambiguous_after_repeated_push(tmp_path):
    models, own = tmp_path / 'models.json', tmp_path / 'ownership.json'
    original = {'models': [mgr._entry('unknown-origin')]}
    models.write_text(json.dumps(original))
    own.write_text(json.dumps({'old': ['unknown-origin']}))
    mgr.merge_provider(models, own, 'old', ['unknown-origin', 'new'])
    mgr.merge_provider(models, own, 'other', ['unknown-origin'])
    assert mgr.remove_provider(models, own, 'old')['removed'] == ['new']
    assert mgr.remove_provider(models, own, 'other')['removed'] == []
    assert json.loads(models.read_text()) == original


def test_user_edits_to_a_managed_entry_survive_cleanup(tmp_path):
    models, own = tmp_path / 'models.json', tmp_path / 'ownership.json'
    mgr.merge_provider(models, own, 'first', ['edited'])
    data = json.loads(models.read_text())
    data['models'][0]['custom'] = 'hand-edited'
    models.write_text(json.dumps(data))
    mgr.merge_provider(models, own, 'second', ['edited'])
    mgr.remove_provider(models, own, 'first')
    assert mgr.remove_provider(models, own, 'second')['removed'] == []
    assert json.loads(models.read_text()) == data


def test_push_can_retry_after_ownership_write_failure(tmp_path, monkeypatch):
    models, own = tmp_path / 'models.json', tmp_path / 'ownership.json'
    real_replace = mgr.os.replace
    def fail_ownership_write(src, dst):
        if dst == own:
            raise PermissionError('cannot replace sidecar')
        real_replace(src, dst)
    with monkeypatch.context() as m:
        m.setattr(mgr.os, 'replace', fail_ownership_write)
        with pytest.raises(PermissionError):
            mgr.merge_provider(models, own, 'first', ['new'])
    assert not models.exists()
    mgr.merge_provider(models, own, 'first', ['new'])
    assert mgr.remove_provider(models, own, 'first')['removed'] == ['new']


def test_failed_catalog_write_does_not_claim_later_manual_entry(tmp_path, monkeypatch):
    models, own = tmp_path / 'models.json', tmp_path / 'ownership.json'
    mgr.merge_provider(models, own, 'first', ['existing'])
    real_replace = mgr.os.replace
    def fail_catalog_write(src, dst):
        if dst == models:
            raise PermissionError('cannot replace catalog')
        real_replace(src, dst)
    with monkeypatch.context() as m:
        m.setattr(mgr.os, 'replace', fail_catalog_write)
        with pytest.raises(PermissionError):
            mgr.merge_provider(models, own, 'first', ['new'])
    data = json.loads(models.read_text())
    data['models'].append(mgr._entry('new'))
    models.write_text(json.dumps(data))
    assert mgr.remove_provider(models, own, 'first')['removed'] == ['existing']
    assert json.loads(models.read_text())['models'] == [mgr._entry('new')]


@pytest.mark.parametrize('operation', ['merge', 'remove'])
def test_interrupted_pair_does_not_leave_permission_to_delete_manual_model(tmp_path, monkeypatch, operation):
    models, own = tmp_path / 'models.json', tmp_path / 'ownership.json'
    if operation == 'remove':
        mgr.merge_provider(models, own, 'first', ['same'])
    real_replace = mgr.os.replace
    def interrupt_after_replace(src, dst):
        real_replace(src, dst)
        raise SystemExit('process terminated after first replacement')
    with monkeypatch.context() as m:
        m.setattr(mgr.os, 'replace', interrupt_after_replace)
        with pytest.raises(SystemExit):
            if operation == 'remove':
                mgr.remove_provider(models, own, 'first')
            else:
                mgr.merge_provider(models, own, 'first', ['same'])
    manual = {'models': [mgr._entry('same')]}
    models.write_text(json.dumps(manual))
    assert mgr.remove_provider(models, own, 'first')['removed'] == []
    assert json.loads(models.read_text()) == manual


def test_cleanup_retains_catalog_when_ownership_write_fails(tmp_path, monkeypatch):
    models, own = tmp_path / 'models.json', tmp_path / 'ownership.json'
    mgr.merge_provider(models, own, 'first', ['same'])
    original = models.read_bytes()
    real_replace = mgr.os.replace
    def fail_ownership_write(src, dst):
        if dst == own:
            raise PermissionError('cannot replace sidecar')
        real_replace(src, dst)
    with monkeypatch.context() as m:
        m.setattr(mgr.os, 'replace', fail_ownership_write)
        with pytest.raises(PermissionError):
            mgr.remove_provider(models, own, 'first')
    assert models.read_bytes() == original
    assert mgr.remove_provider(models, own, 'first')['removed'] == ['same']
