import json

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
