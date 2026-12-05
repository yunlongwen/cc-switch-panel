"""Read the public skills.sh directory and prepare a selected GitHub skill."""
import hashlib
import io
import json
import re
import stat
import time
import zipfile
from pathlib import PurePosixPath
from urllib.parse import quote, urlencode

import httpx
import yaml
from fastapi import HTTPException


SOURCE = re.compile(r'[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}')
SKILL_ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,127}')
MIB = 1024 * 1024


def valid_identity(source, skill_id):
    return (isinstance(source, str) and SOURCE.fullmatch(source)
            and isinstance(skill_id, str) and SKILL_ID.fullmatch(skill_id))


def download(url, limit, deadline):
    started = time.monotonic()
    try:
        with httpx.stream('GET', url, timeout=httpx.Timeout(15, connect=8),
                          headers={'User-Agent': 'ccswitch-panel', 'Accept-Encoding': 'identity'}) as response:
            response.raise_for_status()
            body = bytearray()
            for chunk in response.iter_bytes(65536):
                if len(body) + len(chunk) > limit:
                    raise HTTPException(502, '市场或仓库响应超过大小限制')
                if time.monotonic() - started > deadline:
                    raise HTTPException(504, '市场或仓库下载超时，请重试')
                body.extend(chunk)
            return body
    except httpx.TimeoutException:
        raise HTTPException(504, '连接市场或 GitHub 超时，请重试') from None
    except httpx.HTTPStatusError as error:
        raise HTTPException(502, f'市场或 GitHub 返回 HTTP {error.response.status_code}，请稍后重试') from None
    except httpx.HTTPError:
        raise HTTPException(502, '无法连接市场或 GitHub，请检查服务网络') from None


def read_json(url):
    try:
        value = json.loads(download(url, MIB, 20))
    except (UnicodeError, ValueError, RecursionError):
        value = None
    if not isinstance(value, dict):
        raise HTTPException(502, '市场或 GitHub 返回了无效的数据')
    return value


def search(query):
    if not 2 <= len(query) <= 100:
        raise HTTPException(400, '请输入 2 至 100 个字符的搜索词')
    params = urlencode({'q': query, 'limit': 30})
    rows = read_json(f'https://skills.sh/api/search?{params}').get('skills')
    if not isinstance(rows, list):
        raise HTTPException(502, 'skills.sh 搜索响应缺少技能列表')
    items = []
    seen = set()
    for row in rows[:30]:
        if not isinstance(row, dict) or not valid_identity(row.get('source'), row.get('skillId')):
            continue
        source, skill_id = row['source'], row['skillId']
        identity = (source.lower(), skill_id)
        if identity in seen:
            continue
        seen.add(identity)
        name, installs = row.get('name'), row.get('installs')
        items.append({'source': source, 'skillId': skill_id,
                      'name': name[:200] if isinstance(name, str) and name else skill_id,
                      'installs': installs if type(installs) is int and installs >= 0 else None})
    return items


def manifest_metadata(archive, entry):
    with archive.open(entry) as file:
        head = file.read(16384).decode('utf-8-sig', 'replace').replace('\r\n', '\n')
    match = re.match(r'^---[ \t]*\n(.*?)\n---[ \t]*(?:\n|$)', head, re.S)
    if match:
        try:
            # Inspect scalar metadata without expanding YAML aliases or constructing objects.
            node = yaml.compose(match[1], Loader=yaml.BaseLoader)
            if isinstance(node, yaml.MappingNode):
                return {k.value: v.value for k, v in node.value
                        if isinstance(k, yaml.ScalarNode) and isinstance(v, yaml.ScalarNode)}
        except (yaml.YAMLError, RecursionError):
            pass
    return {}


def unpack_skill(archive, manifest_name, destination):
    entries = archive.infolist()
    if len(entries) > 30000:
        raise HTTPException(422, '仓库文件过多')
    files = {}
    matches = []
    roots = set()
    for entry in entries:
        parts = entry.filename.rstrip('/').split('/')
        if any(part in ('', '.', '..') or '\\' in part for part in parts):
            raise HTTPException(422, '仓库中含无效的文件路径')
        roots.add(parts[0])
        if entry.is_dir():
            continue
        path = PurePosixPath(*parts[1:])
        if len(parts) < 2 or path in files:
            raise HTTPException(422, '仓库中含重复或无效的文件路径')
        files[path] = entry
        if path.name == 'SKILL.md':
            metadata = manifest_metadata(archive, entry)
            if metadata.get('name') == manifest_name:
                matches.append((path, metadata))
    if len(roots) != 1 or len(matches) != 1:
        raise HTTPException(409, '无法按所选技能名称唯一匹配仓库内的 SKILL.md')
    manifest, metadata = matches[0]
    selected = sorted((p.relative_to(manifest.parent), entry) for p, entry in files.items()
                      if p.is_relative_to(manifest.parent))
    if len(selected) > 4096 or sum(entry.file_size for _, entry in selected) > 64 * MIB:
        raise HTTPException(422, '所选技能超过安装大小限制')
    digest = hashlib.sha256()
    for relative, entry in selected:
        mode = entry.external_attr >> 16
        if stat.S_IFMT(mode) not in (0, stat.S_IFREG):
            raise HTTPException(422, '所选技能包含符号链接或特殊文件')
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        data = archive.read(entry)
        with target.open('xb') as file:
            file.write(data)
        if mode & 0o111:
            target.chmod(0o755)
        if all(not part.startswith('.') for part in relative.parts):
            digest.update(str(relative).encode() + b'\0')
            digest.update(data)
            digest.update(b'\0')
    return str(manifest), metadata.get('description', '')[:4096], digest.hexdigest()


def prepare(source, manifest_name, destination):
    branch = read_json(f'https://api.github.com/repos/{source}').get('default_branch')
    if not isinstance(branch, str) or not branch or any(part in ('', '.', '..') for part in branch.split('/')):
        raise HTTPException(502, 'GitHub 未返回有效的默认分支')
    url = f'https://codeload.github.com/{source}/zip/refs/heads/{quote(branch, safe="/")}'
    contents = download(url, 64 * MIB, 120)
    try:
        with zipfile.ZipFile(io.BytesIO(contents)) as archive:
            manifest, description, digest = unpack_skill(archive, manifest_name, destination)
    except (zipfile.BadZipFile, RuntimeError, ValueError, NotImplementedError):
        raise HTTPException(502, 'GitHub 返回的仓库文件无效') from None
    return branch, f'https://github.com/{source}/blob/{branch}/{manifest}', description, digest
