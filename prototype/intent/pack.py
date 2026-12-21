"""Pack the same-key interaction prototype with no network or runtime dependencies."""
from base64 import b64encode
from html import escape
from pathlib import Path
import argparse

HERE = Path(__file__).resolve().parent
LIB = HERE.parent / "library"
WORK = HERE.parent / "workbench"
QUICK = HERE.parent / "quickpick"
FONT = HERE.parents[1] / "ui/fonts"


def read(path):
    return path.read_text(encoding="utf-8")


def data(path, mime):
    return "data:" + mime + ";base64," + b64encode(path.read_bytes()).decode("ascii")


def section(source, start, end):
    if source.count(start) != 1:
        raise ValueError("Shared source changed at " + start)
    offset = source.index(start)
    return source[offset:source.index(end, offset + len(start))].strip()


def build():
    base = read(LIB / "shell.html.in")
    doc = section(base, '<section id="editor"', '<section id="sourceApp"')
    doc = doc.replace("收下选区", "复制选区").replace('data-icon="plus"', 'data-icon="copy"')
    doc = doc.replace('<button id="grabText"', '<div id="docActions"><button id="grabText"')
    doc = doc.replace('复制选区</button>', '复制选区</button>'
                      '<button id="pasteClip" type="button" class="quiet" disabled '
                      'title="粘贴模拟内容（Ctrl+V）"><i data-icon="clipboard"></i>粘贴</button></div>'
                      '<div id="docInsert" hidden data-review-label="文档粘贴预览"></div>')
    wx = section(base, '<div id="wxShield"', '<section id="deskHint"')
    wx = wx.replace("点「完成」模拟微信截图", "完成后只更新模拟剪贴板")
    wx = wx.replace("WX_IMAGE_URI", data(LIB / "relay-sample.svg", "image/svg+xml"))
    manager = section(base, '<section id="manager"', '\n  </div>\n</main>')
    shell = read(HERE / "shell.html.in").replace("<!--DOCUMENT-->", doc)
    shell = shell.replace("<!--WECHAT-->", wx).replace("<!--LIBRARY-->", manager)

    sheets = [LIB/"library.css", LIB/"capture.css", LIB/"wechat.css",
              WORK/"annotations.css", HERE/"intent.css"]
    styles = "\n".join(read(p) for p in sheets)
    styles = styles.replace("FONT_URL", data(FONT/"NotoSansSC-UI.woff2", "font/woff2"))
    modules = [read(QUICK/"vendor/pinyin-pro.min.js"), read(QUICK/"search.js"),
               read(WORK/"art.js"), read(WORK/"fixtures.js"),
               section(read(WORK/"model.js"), "function listFor(", "function enqueue("),
               read(WORK/"annotations.js").replace("shanji-workbench-review","shanji-intent-review"),
               "const BOARD_PHOTO='"+data(LIB/"board.png","image/png")+"';",
               read(LIB/"records.js"), read(LIB/"visuals.js"), read(LIB/"capture.js"),
               read(HERE/"press.js")]
    runtime = [read(HERE/"icons.js"),read(LIB/"start.js"),read(LIB/"manage.js"),
               read(LIB/"window.js"),read(HERE/"media.js"),read(HERE/"collect.js")]
    # Bind the previous simulator's completion callback to the demo clipboard only.
    wx_code = read(LIB/"wechat.js")
    # Launch the fixture via its explicit page button. Do not bind the legacy Alt+A here.
    old_key = section(wx_code, "if(!active() && !floating() && !modal() && e.altKey", "if(!selecting())return;")
    wx_code = wx_code.replace("      " + old_key, "")
    runtime.append("const wechat=((launch)=>{\n"+wx_code+
                   "\nreturn wechat;\n})(receiveSnip);")
    runtime += [read(HERE/"keys.js"), read(HERE/"finish.js")]
    modules.append("'use strict';\ndocument.addEventListener('DOMContentLoaded',()=>{\n"+
                   "\n".join(runtime)+"\n});")
    code = "\n;\n".join(modules)
    if "</script" in code.lower() or "</style" in styles.lower():
        raise ValueError("Invalid inline code boundary")
    page = shell.replace("/*BUNDLE_STYLE*/",styles).replace("/*BUNDLE_CODE*/",code)
    license_text = escape(read(FONT/"OFL.txt"))
    return page.replace("</body>",'<template id="fontLicense">'+license_text+
                        '</template>\n</body>').encode("utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", type=Path, nargs="?", default=HERE/"index.html")
    dest = parser.parse_args().target
    if dest.suffix.lower() != ".html":
        parser.error("Use an HTML destination")
    raw = build()
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_bytes(raw)
    print(dest.name,len(raw),"bytes")
