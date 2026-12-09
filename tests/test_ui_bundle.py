import json
from html.parser import HTMLParser
from pathlib import Path
from runtime_info import source_build_id, source_version

ROOT = Path(__file__).resolve().parents[1]


class PageInspector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []
        self.external_assets = []
        self.style_blocks = 0
        self.script_blocks = 0

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if 'id' in values:
            self.ids.append(values['id'])
        if tag == 'script':
            self.script_blocks += 1
            if values.get('src'):
                self.external_assets.append(values['src'])
        if tag == 'link' and values.get('rel') == 'stylesheet':
            self.external_assets.append(values.get('href'))
        if tag == 'style':
            self.style_blocks += 1


def test_built_page_is_self_contained_and_current():
    page = (ROOT / 'index.html').read_text()
    version = source_build_id(ROOT)
    release = source_version(ROOT)
    assert '<title>CC Switch Panel · Agent 工作空间</title>' in page
    assert json.loads((ROOT / 'runtime-build.json').read_text()) == {'build_id': version, 'version': release}
    assert f'name="ccswitch-build" content="{version}"' in page, 'Run python3 scripts/build_frontend.py'
    assert f'<meta name="ccswitch-version" content="{release}">' in page
    inspector = PageInspector()
    inspector.feed(page)
    assert not inspector.external_assets, 'Core styling and behavior must not rely on separate routes'
    assert inspector.style_blocks == 1 and inspector.script_blocks == 1
    assert len(inspector.ids) == len(set(inspector.ids))
    assert 'model-drawer' in inspector.ids
    assert 'search-dialog' in inspector.ids
    assert '<!-- APP_' not in page


def test_shell_keeps_editing_out_of_default_workspace():
    shell = (ROOT / 'ui/shell.html').read_text()
    assert '<title>CC Switch Panel · Agent 工作空间</title>' in shell
    inspector = PageInspector()
    inspector.feed(shell)
    assert 'model-drawer' in inspector.ids
    assert 'model-form' not in inspector.ids
    assert 'connection-list' in inspector.ids
    assert 'open-search' in inspector.ids
