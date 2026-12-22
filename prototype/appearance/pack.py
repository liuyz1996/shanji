"""Build a self-contained visual review of the Windows client in three styles."""
import base64
import json
from pathlib import Path
from urllib.parse import quote

import frame


HERE = Path(__file__).resolve().parent
LIBRARY = HERE.parent / "library"
SYMBOLS = {
    "chat": '<path d="M6 17 3 19l.7-4a7 7 0 0 1-1.2-4c0-4 4-7 8.6-7 4.2 0 8 2.6 8.5 6M10 17a8 8 0 0 1-4-.3"/><path d="M20 18.6 21 21l-3-1.3a7 7 0 0 1-2 .3c-3.4 0-6-2.4-6-5.2S12.6 10 16 10s6 2.2 6 5q0 2-2 3.6Z"/><path d="M7 9h.1M12 9h.1M14 15h.1M18 15h.1"/>',
    "photo": '<rect x="3" y="4" width="18" height="16" rx="3"/><circle cx="9" cy="9" r="1.25"/><path d="m5 19 7-7 7 7m-4-4 4-4 2 2"/>',
    "mail": '<rect x="2" y="4" width="20" height="16" rx="3"/><path d="m3 6 9 7 9-7"/>',
    "pen": '<path d="m5 14 10-10a2.7 2.7 0 0 1 4 4L9 18l-6 2zM13 6l5 5M14 20h7"/>',
    "page": '<path d="M5 4a2 2 0 0 1 2-2h7l5 5v13a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2ZM14 2v6h5M9 12h6m-6 4h6"/>',
    "globe": '<circle cx="12" cy="12" r="10"/><ellipse cx="12" cy="12" rx="4" ry="10"/><path d="M2 12h20"/>',
}


def read(name):
    return (HERE / name).read_text(encoding="utf-8")


def embedded(name, kind):
    encoded = base64.b64encode((LIBRARY / name).read_bytes()).decode("ascii")
    return "data:image/" + kind + ";base64," + encoded


def styles():
    css = read("surface.css")
    for k, art in SYMBOLS.items():
        vector = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
                  'stroke="black" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.85">'
                  + art + '</svg>')
        css = css.replace("@@" + k + "@@", "data:image/svg+xml," + quote(vector, safe=""))
    assert "@@" not in css
    return css


def document():
    fixture = (read("scenes.js")
               .replace("__BOARD_DATA__", embedded("board.png", "png"))
               .replace("__DIAGRAM_DATA__", embedded("relay-sample.svg", "svg+xml")))
    return frame.build().replace("/*SJ_SKIN*/", styles()).replace("/*SJ_SCENES*/", fixture)


def generate():
    packed = json.dumps(document(), ensure_ascii=False).replace("<", r"\u003c")
    shell = read("template.html")
    result = (shell.replace("/* GALLERY_CSS */", read("gallery.css"))
              .replace("/* GALLERY_JS */", read("gallery.js"))
              .replace("__PAYLOAD__", packed))
    return result.encode("utf-8")


if __name__ == "__main__":
    payload = generate()
    target = HERE / "index.html"
    target.write_bytes(payload)
    print(target, len(payload))
