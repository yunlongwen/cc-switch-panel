"""把面板各连接同步到的模型目录并入 codex 原生 /model 目录文件(models.json)。

设计约束:
- models.json 只写官方字段;归属关系(哪个连接声明了哪些模型)记在 side-car 文件
  ccswitch-model-ownership.json,绝不往 models.json 塞面板私有字段,避免 codex 校验失败。
- 非面板管理的条目(用户手工添加的)永远原样保留,合并与清理都不触碰。
- 新增条目使用保守的官方字段模板(context_window 取 128000,准确元数据以
  连接方"同步模型"拉到的远端目录为准时由调用方传入 metadata 覆盖)。
"""
import json
import os

ENTRY_TEMPLATE = {
    'display_name': '',
    'description': '',
    'default_reasoning_level': 'high',
    'supported_reasoning_levels': [
        {'effort': 'low', 'description': 'Light reasoning'},
        {'effort': 'high', 'description': 'Enhanced reasoning'},
        {'effort': 'max', 'description': 'Deep reasoning'},
    ],
    'shell_type': 'shell_command',
    'visibility': 'list',
    'supported_in_api': True,
    'priority': 5,
    'base_instructions': '',
    'supports_reasoning_summaries': True,
    'default_reasoning_summary': 'none',
    'support_verbosity': False,
    'apply_patch_tool_type': 'freeform',
    'truncation_policy': {'mode': 'bytes', 'limit': 10000},
    'context_window': 128000,
    'max_context_window': 128000,
    'effective_context_window_percent': 95,
    'supports_parallel_tool_calls': True,
    'experimental_supported_tools': [],
    'input_modalities': ['text'],
}


def _load_json(path, default):
    try:
        with open(path, encoding='utf-8') as f:
            value = json.load(f)
    except (OSError, ValueError):
        return default
    return value if isinstance(value, dict) else default


def _atomic_write(path, data):
    tmp = str(path) + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def _entry(slug, metadata=None):
    if isinstance(metadata, dict) and metadata:
        entry = dict(ENTRY_TEMPLATE)
        entry.update({k: v for k, v in metadata.items() if k != 'id' and k != 'slug'})
        entry['slug'] = slug
        entry.setdefault('display_name', slug)
        entry.setdefault('visibility', 'list')
        return entry
    entry = dict(ENTRY_TEMPLATE)
    entry['slug'] = slug
    entry['display_name'] = slug
    return entry


def merge_provider(models_path, ownership_path, provider_id, slugs, metadata_by_slug=None):
    """把 provider_id 声明的模型并入 models.json,并登记归属。

    已存在的条目不改动(先写入者持有);文件缺失或损坏时按空目录重建。
    """
    file = _load_json(models_path, {'models': []})
    entries = file.get('models')
    if not isinstance(entries, list):
        entries = []
    ownership = _load_json(ownership_path, {})
    clean = []
    seen = set()
    for s in slugs or []:
        slug = str(s).strip()
        if slug and slug not in seen:
            seen.add(slug)
            clean.append(slug)
    owned = set(ownership.get(provider_id) or [])
    index = {e.get('slug'): e for e in entries if isinstance(e, dict)}
    added = []
    for slug in clean:
        owned.add(slug)
        if slug not in index:
            entry = _entry(slug, (metadata_by_slug or {}).get(slug))
            entries.append(entry)
            index[slug] = entry
            added.append(slug)
    ownership[provider_id] = sorted(owned)
    _atomic_write(models_path, {'models': entries})
    _atomic_write(ownership_path, ownership)
    return {'added': added, 'kept': [s for s in clean if s not in added], 'total': len(entries)}


def remove_provider(models_path, ownership_path, provider_id):
    """连接被删除时,清理它独占声明的模型;被其他连接共享的模型保留。"""
    file = _load_json(models_path, {'models': []})
    entries = file.get('models') or []
    ownership = _load_json(ownership_path, {})
    mine = set(ownership.get(provider_id) or [])
    others = set()
    for pid, slugs in ownership.items():
        if pid != provider_id:
            others |= set(slugs or [])
    removed = sorted(mine - others)
    if removed:
        entries = [e for e in entries if not (isinstance(e, dict) and e.get('slug') in removed)]
        _atomic_write(models_path, {'models': entries})
    ownership.pop(provider_id, None)
    _atomic_write(ownership_path, ownership)
    return {'removed': removed}
