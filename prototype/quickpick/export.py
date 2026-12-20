"""Bundle the self-contained QuickPick prototype and its licensed Chinese font."""
import argparse
from base64 import b64encode
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
FONTS = HERE.parents[1] / 'ui/fonts'


def build():
    page = (HERE / 'index.html').read_text(encoding='utf-8')
    face = b64encode((FONTS / 'NotoSansSC-UI.woff2').read_bytes()).decode('ascii')
    license_text = escape((FONTS / 'OFL.txt').read_text(encoding='utf-8'))
    resource = '../../ui/fonts/NotoSansSC-UI.woff2'
    assert page.count(resource) == 1
    page = page.replace(resource, 'data:font/woff2;base64,' + face)
    page = page.replace("font-src 'self' file: data:", "font-src data:")
    page = page.replace("script-src 'self' file: 'unsafe-inline'", "script-src 'unsafe-inline'")
    for filename in ('vendor/pinyin-pro.min.js', 'search.js'):
        marker = f'<script src="{filename}"></script>'
        script = (HERE / filename).read_text(encoding='utf-8')
        if page.count(marker) != 1 or '</script' in script.lower():
            raise ValueError(f'Cannot inline {filename}')
        page = page.replace(marker, '<script>\n' + script + '\n</script>')
    return page.replace('</body>', '<template id="font-license">' + license_text + '</template>\n</body>')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path, nargs='?', default=HERE / 'standalone.html')
    output = parser.parse_args().output
    if output.resolve() == (HERE / 'index.html').resolve():
        parser.error('Use a different destination from the editable source')
    output.write_bytes(build().encode('utf-8'))
    print(output.name, output.stat().st_size, 'bytes')
