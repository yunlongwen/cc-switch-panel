"""把面板各连接同步到的模型目录并入 codex 原生 /model 目录文件(models.json)。

设计约束:
- models.json 只写官方字段;归属关系(哪个连接声明了哪些模型)记在 side-car 文件
  ccswitch-model-ownership.json,绝不往 models.json 塞面板私有字段,避免 codex 校验失败。
- 非面板管理的条目(用户手工添加的)永远原样保留,合并与清理都不触碰。
- 新增条目使用保守的官方字段模板(context_window 取 128000,准确元数据以
  连接方"同步模型"拉到的远端目录为准时由调用方传入 metadata 覆盖)。
"""
import hashlib
import json
import os
from pathlib import Path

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


def _load_json(path, default, *, rebuild=False):
    try:
        with open(path, encoding='utf-8') as f:
            value = json.load(f)
    except FileNotFoundError:
        return default
    except ValueError:
        if rebuild:
            return default
        raise
    if not isinstance(value, dict):
        if rebuild:
            return default
        raise ValueError('模型目录文件格式无效')
    return value


def _ownership(path):
    claims = _load_json(path, {})
    for pid, records in claims.items():
        # Old lists recorded every requested slug, including manual entries.
        if isinstance(records, list) and all(isinstance(s, str) for s in records):
            claims[pid] = dict.fromkeys(records)
        elif not isinstance(records, dict):
            raise ValueError('模型归属文件格式无效')
    return claims


def _fingerprint(entry):
    value = json.dumps(entry, sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(value.encode()).hexdigest()


def _replace_bytes(path, data):
    tmp = str(path) + '.tmp'
    with open(tmp, 'wb') as f:
        f.write(data)
    os.replace(tmp, path)


def _atomic_write(path, data):
    _replace_bytes(path, json.dumps(data, ensure_ascii=False, indent=2).encode())


def _write_pair(first_path, first_data, second_path, second_data):
    """Restore the first file on I/O failure. Callers choose a crash-safe order."""
    first_path = Path(first_path)
    try:
        original = first_path.read_bytes()
    except FileNotFoundError:
        original = None
    _atomic_write(first_path, first_data)
    try:
        _atomic_write(second_path, second_data)
    except OSError:
        if original is None:
            first_path.unlink()
        else:
            _replace_bytes(first_path, original)
        raise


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
    file = _load_json(models_path, {'models': []}, rebuild=True)
    entries = file.get('models')
    if not isinstance(entries, list):
        entries = []
    ownership = _ownership(ownership_path)
    clean = []
    seen = set()
    for s in slugs or []:
        slug = str(s).strip()
        if slug and slug not in seen:
            seen.add(slug)
            clean.append(slug)
    owned = dict(ownership.get(provider_id, {}))
    managed = {(s, digest) for claims in ownership.values()
               for s, digest in claims.items() if isinstance(digest, str)}
    index = {e['slug']: e for e in entries if isinstance(e, dict) and isinstance(e.get('slug'), str)}
    added = []
    for slug in clean:
        if slug in index:
            digest = _fingerprint(index[slug])
            if (slug, digest) in managed:
                owned[slug] = digest
        else:
            entry = _entry(slug, (metadata_by_slug or {}).get(slug))
            entries.append(entry)
            owned[slug] = _fingerprint(entry)
            added.append(slug)
    changed_claims = ownership.get(provider_id, {}) != owned
    ownership[provider_id] = owned
    if added:
        file['models'] = entries
        if changed_claims:
            # A crash between replacements can only leave a new entry unclaimed.
            _write_pair(models_path, file, ownership_path, ownership)
        else:
            _atomic_write(models_path, file)
    elif changed_claims:
        _atomic_write(ownership_path, ownership)
    return {'added': added, 'kept': [s for s in clean if s not in added], 'total': len(entries)}


def remove_provider(models_path, ownership_path, provider_id):
    """连接被删除时,清理它独占声明的模型;被其他连接共享的模型保留。"""
    ownership = _ownership(ownership_path)
    if provider_id not in ownership:
        return {'removed': []}
    mine = ownership.pop(provider_id)
    others = {slug for claims in ownership.values() for slug in claims}
    file = _load_json(models_path, {'models': []})
    entries = file.get('models', [])
    if not isinstance(entries, list):
        raise ValueError('模型列表格式无效')
    removed = set()
    kept = []
    for entry in entries:
        slug = entry.get('slug') if isinstance(entry, dict) else None
        if (isinstance(slug, str) and mine.get(slug) and slug not in others
                and slug not in removed and mine[slug] == _fingerprint(entry)):
            removed.add(slug)
        else:
            kept.append(entry)
    if removed:
        file['models'] = kept
        # Release the claim first so a retry cannot delete a recreated entry.
        _write_pair(ownership_path, ownership, models_path, file)
    else:
        _atomic_write(ownership_path, ownership)
    return {'removed': sorted(removed)}
