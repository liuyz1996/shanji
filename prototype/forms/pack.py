"""Make the stand-alone forms prototype. No live desktop bridge or network."""
import base64
import json
import re
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROTO = HERE.parent
UI = PROTO.parent / 'ui'


def read(name):
    return (HERE / name).read_text(encoding='utf-8')


def data(path, mime):
    return 'data:' + mime + ';base64,' + base64.b64encode(path.read_bytes()).decode('ascii')


def build():
    css = '\n'.join(read(f) for f in ('layout.css','workspace.css','capture.css','sheets.css','responsive.css','feedback.css'))
    css = css.replace('FONT_DATA', data(UI / 'fonts/NotoSansSC-UI.woff2', 'font/woff2'))
    sources = {'board':data(PROTO/'library/board.png','image/png'),
               'diagram':data(PROTO/'library/relay-sample.svg','image/svg+xml')}
    fixtures = read('../workbench/fixtures.js').split('const variants=')[0]
    # The two independent tools load before the application closure.
    payload = [read('../quickpick/vendor/pinyin-pro.min.js'),read('../quickpick/search.js'),
               read('../intent/press.js'),read('feedback.js'),"(() => {\n'use strict'",
               "const originalPage='<!doctype html>\\n'+document.documentElement.outerHTML",
               'const images='+json.dumps(sources),fixtures,read('../workbench/art.js'),read('icons.js'),read('picker.js'),
               read('wallpaper.js'),read('model.js'),read('desk.js'),read('workspace.js'),
               read('capture.js'),read('sheets.js'),read('runtime.js'), '})();']
    code='\n;\n'.join(payload)
    if re.search(r'</script',code,re.I) or '</style' in css.lower():
        raise ValueError('Embedded closing tag')
    license_text=escape((UI/'fonts/OFL.txt').read_text(encoding='utf-8'))
    doc=read('shell.html.in').replace('<main id="stage">','<template id="fontLicense">'+license_text+'</template>\n<main id="stage">')
    return doc.replace('/*STYLE*/',css).replace('/*CODE*/',code).encode('utf-8')


if __name__ == '__main__':
    raw=build()
    (HERE/'index.html').write_bytes(raw)
    print('Offline page',len(raw),'bytes')
