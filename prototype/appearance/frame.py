"""Build an offline, opaque-origin srcdoc for the actual Windows UI."""
from base64 import b64encode
from html import escape
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
UI = ROOT / "ui"
QUICK = HERE.parent / "quickpick"
# CSS in reference.html was authored against the Qt backing store, not the
# cropped visible part. Freeze its units without changing the outer viewport.
VIEW = {"w": 1408, "h": 1236}
STYLES = ("typography", "menu", "icons", "flows", "media", "bindings")
SCRIPTS = ("suggestions", "floating", "icons", "workspace", "review", "discovery",
           "folders", "importing", "navigation", "dates", "logs", "menu",
           "bindings", "media", "desktop")
POLICY = (
    "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
    "img-src data: blob:; font-src data:; connect-src 'none'; object-src 'none'; "
    "base-uri 'none'; form-action 'none'; frame-src 'none'; worker-src 'none'"
)
FIXED = """
html,body {margin:0;overflow:hidden;background:transparent!important}
#wall,#desk,#deskNote,#sim,#hint,#edge {display:none!important}
html body #shelf,html body.importing #shelf {
  top:0!important;left:0!important;transform:none!important;box-shadow:none;
  max-width:none;max-height:none
}
#shelf .resize-grip {pointer-events:none}
#shelf header {cursor:default}
"""


def _text(path):
    return path.read_text(encoding="utf-8")


def _between(source, start, end, new):
    left = source.index(start)
    right = source.index(end, left + len(start))
    return source[:left] + new + source[right:]


def _css(text):
    def pixel(match):
        return f"{float(match[1]) * VIEW[match[2]] / 100:g}px"

    def desktop(match):
        dim, limit = match.groups()
        return "@media all" if VIEW[dim[0]] <= float(limit) else "@media not all"

    text = re.sub(r"@media\s*\(max-(width|height):\s*([\d.]+)px\)", desktop, text)
    return re.sub(r"(?<![\w.])(\d+(?:\.\d+)?)d?v([wh])\b", pixel, text)


def _reference():
    source = _text(UI / "reference.html")
    source = source.replace('<meta charset="utf-8">', '<meta charset="utf-8">'
                            f'<meta http-equiv="Content-Security-Policy" content="{POLICY}">', 1)
    source = re.sub(r"<style>(.*?)</style>", lambda m: "<style>" + _css(m[1]) + "</style>",
                    source, flags=re.S)
    # Inert wallpaper, system clipboard and preference paths. The actual card,
    # task, project, search and confirmation handlers below are retained.
    source = _between(source, "scene($('#wall'));", "let pic=", "")
    source = source.replace("art.toDataURL('image/jpeg',.88)", "window.previewPixel")
    source = source.replace("rawShot=drawAgenda();payloads[2].img=rawShot.toDataURL();",
                            "payloads[2].img=window.previewPixel;")
    source = source.replace("clock();setInterval(clock,15000);", "")
    source = source.replace("localStorage.", "window.previewPrefs.")
    source = _between(source, "function clip(v){", "function dialog(",
                      "function clip(){window.previewBlocked()}\n")
    source = _between(source, "document.addEventListener('copy',", "document.addEventListener('dragleave',",
                      "document.onpaste=window.previewBlocked;\n")
    return source


def _script(name):
    code = _text(UI / (name + ".js"))
    # Keep any CSS created by production modules before the user-selected skin.
    if name == "desktop":
        code = _between(code, "  const style = document.createElement('style');",
                        "  new QWebChannel(", """  const styles = document.fonts.load(
    '400 14px "Shanji SC"', '闪记').catch(() => []);
""")
    if name == "logs":
        code = _between(code, "    copy.onclick = () => {", "    actions.append(copy);",
                        "    copy.onclick = window.previewBlocked;\n")
    if name == "folders":
        code = code.replace("确认后会在磁盘新建空文件夹，关联仅保存在闪记中",
                            "仅模拟新建和关联，不写入磁盘")
    return code.replace("document.head.append(", "document.getElementById('previewSkin').before(")


def _tag(code):
    if "</script" in code.lower():
        raise ValueError("Invalid inline script")
    return "<script>\n" + code + "\n</script>\n"


def build():
    """Leave three unique slots for the appearance runner. No paths in the result."""
    source = _reference()
    css = "\n".join(_css(_text(UI / (name + ".css"))) for name in STYLES)
    font = b64encode((UI / "fonts/NotoSansSC-UI.woff2").read_bytes()).decode("ascii")
    logo = b64encode((UI / "shanji.svg").read_bytes()).decode("ascii")
    css = css.replace("fonts/NotoSansSC-UI.woff2", "data:font/woff2;base64," + font)
    css = css.replace("shanji.svg", "data:image/svg+xml;base64," + logo)
    if "</style" in css.lower():
        raise ValueError("Invalid inline CSS")
    head = ("<style>" + css + FIXED + "</style>\n"
            '<style id="previewSkin">/*SJ_SKIN*/</style>\n' +
            _tag("window.previewConfig=__SJ_CONFIG__;") + _tag(_text(HERE / "mock.js")))
    source = source.replace("</style>", "</style>\n" + head, 1)
    modules = [_text(QUICK / "vendor/pinyin-pro.min.js"), _text(QUICK / "search.js")]
    modules.extend(_script(name) for name in SCRIPTS[:-1])
    modules.extend(["/*SJ_SCENES*/", _script("desktop")])
    body = "".join(_tag(module) for module in modules)
    body += '<template id="previewFontLicense">' + escape(_text(UI / "fonts/OFL.txt")) + "</template>"
    result = source.replace("</body>", body + "\n</body>", 1)
    for token in ("/*SJ_SKIN*/", "/*SJ_SCENES*/", "__SJ_CONFIG__"):
        if result.count(token) != 1:
            raise ValueError(f"Missing or duplicate frame slot: {token}")
    return result
