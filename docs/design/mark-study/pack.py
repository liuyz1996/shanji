"""Export the name-independent design review as HTML plus an icon-only archive."""
from base64 import b64encode
import json
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parent
IDS = 'ABCDEFGHIJ'
MIME = {'.ico': 'image/x-icon', '.svg': 'image/svg+xml', '.png': 'image/png'}
INDEX = '图标验证-换名试装.html'
ARCHIVE = '图标验证-十款素材.zip'


def data_uri(path):
    value = b64encode(path.read_bytes()).decode('ascii')
    return f'data:{MIME[path.suffix]};base64,{value}'


def standalone():
    names = ['floating.png', 'library.png', 'comparison.png']
    for key in IDS:
        names.extend(f'art/{key}{suffix}' for suffix in ['.svg', '-mono.svg', '.ico'])
        names.extend(f'parts/{key}-{i}.svg' for i in [1, 2])
    data = {name: data_uri(ROOT / name) for name in names}
    html = (ROOT / 'index.html').read_text(encoding='utf-8')
    css = (ROOT / 'study.css').read_text(encoding='utf-8')
    js = (ROOT / 'study.js').read_text(encoding='utf-8')
    if js.count('const assets = {};') != 1 or len(data) != 53:
        raise ValueError('Unexpected source or incomplete resources')
    js = js.replace('const assets = {};', 'const assets = ' + json.dumps(data) + ';')
    html = html.replace('<link rel="stylesheet" href="study.css">', f'<style>{css}</style>')
    html = html.replace('<script src="study.js"></script>', f'<script>{js}</script>')
    if 'const assets = {' not in html or '<style>' not in html:
        raise ValueError('Unable to bundle offline assets')
    return html


def build(target):
    target.mkdir(parents=True, exist_ok=True)
    page, archive = target / INDEX, target / ARCHIVE
    if page.exists() or archive.exists():
        raise FileExistsError('Use a new export directory.')
    with page.open('x', encoding='utf-8', newline='\n') as stream:
        stream.write(standalone())
    names = [key + suffix for key in IDS for suffix in ('.svg', '-mono.svg', '.ico')]
    with zipfile.ZipFile(archive, 'x', zipfile.ZIP_DEFLATED) as bundle:
        for name in names:
            bundle.write(ROOT / 'art' / name, arcname=name)
    with zipfile.ZipFile(archive) as bundle:
        if bundle.testzip() or bundle.namelist() != names:
            raise ValueError('Invalid archive')
        for name in names:
            if bundle.read(name) != (ROOT / 'art' / name).read_bytes():
                raise ValueError('Unexpected contents in ' + name)
    print(page, page.stat().st_size)
    print(archive, archive.stat().st_size)


if __name__ == '__main__':
    build(Path(sys.argv[1]).resolve())
