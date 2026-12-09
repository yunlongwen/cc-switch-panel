"""Build the self-contained page; no CDN or separate CSS/JS requests required."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from runtime_info import source_build_id, source_version
shell = (ROOT / 'ui/shell.html').read_text()
css = (ROOT / 'static/app.css').read_text()
js = (ROOT / 'static/app.js').read_text()
if '</style' in css.lower() or '</script' in js.lower():
    raise SystemExit('Source contains an unexpected closing HTML tag')
version = source_build_id(ROOT)
release = source_version(ROOT)
if not release:
    raise SystemExit('VERSION is missing or invalid; expected MAJOR.MINOR.PATCH')
result = shell.replace('<!-- APP_STYLES -->', f'<meta name="ccswitch-build" content="{version}">\n<meta name="ccswitch-version" content="{release}">\n<style>\n{css}\n</style>')
result = result.replace('<!-- APP_SCRIPT -->', f'<script>\n{js}\n</script>')
target = ROOT / 'index.html'
temp = ROOT / '.index.build.tmp'
temp.write_text(result)
temp.replace(target)
manifest_temp = ROOT / '.runtime-build.tmp'
manifest_temp.write_text(json.dumps({'build_id': version, 'version': release}) + '\n', encoding='utf-8')
manifest_temp.replace(ROOT / 'runtime-build.json')
print(f'Built index.html · {version} · {len(result.encode()):,} bytes · self-contained CSS/JS')
