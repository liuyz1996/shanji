"""Export the two-window demo as an offline HTML with no external resources."""
from __future__ import annotations
import argparse
from base64 import b64encode
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
QUICK = HERE.parent / 'quickpick'
EARLIER = HERE.parent / 'workbench'
FONT = HERE.parents[1] / 'ui/fonts'


def load(path):
    return path.read_text(encoding="utf-8")


def data(path, mime):
    return "data:"+mime+";base64,"+b64encode(path.read_bytes()).decode("ascii")


def build():
    shell = load(HERE / 'shell.html.in')
    shell = shell.replace('WX_IMAGE_URI', data(HERE / 'relay-sample.svg', 'image/svg+xml'))
    sheets = [HERE/'library.css', HERE/'capture.css', HERE/'wechat.css', EARLIER/'annotations.css']
    styles = '\n'.join(load(path) for path in sheets)
    styles = styles.replace('FONT_URL',data(FONT/'NotoSansSC-UI.woff2','font/woff2'))
    code = [load(QUICK/'vendor/pinyin-pro.min.js'),load(QUICK/'search.js')]
    code.extend(load(EARLIER / name) for name in ['art.js','fixtures.js'])
    # Share the search rules, but not the state of the earlier prototype.
    old = load(EARLIER / 'model.js')
    code.append(old[old.index('function listFor('):old.index('function enqueue(')])
    code.append(load(EARLIER/'annotations.js').replace('shanji-workbench-review','shanji-library-review'))
    code.append("const BOARD_PHOTO='"+data(HERE/'board.png','image/png')+"';")
    code.extend(load(HERE/name) for name in ['records.js','visuals.js','capture.js'])
    controls = '\n'.join(load(HERE/name) for name in ['start.js','manage.js','window.js','desktop.js','wechat.js','finish.js'])
    code.append("'use strict';\ndocument.addEventListener('DOMContentLoaded',()=>{\n"+controls+"\n});")
    modules = '\n;\n'.join(code)
    if '</script' in modules.lower() or '</style' in styles.lower():
        raise ValueError('Unexpected inline closing tag')
    license_text = escape(load(FONT/'OFL.txt'))
    page=shell.replace('/*BUNDLE_STYLE*/',styles).replace('/*BUNDLE_CODE*/',modules)
    return page.replace('</body>','<template id="fontLicense">'+license_text+'</template>\n</body>').encode('utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target',type=Path,nargs='?',default=HERE/'index.html')
    target=parser.parse_args().target
    if target.suffix.lower()!='.html':
        parser.error("Use an HTML destination")
    payload=build()
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_bytes(payload)
    print(target.name,len(payload),'bytes')
