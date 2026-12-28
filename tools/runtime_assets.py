"""List the desktop's local scripts in load order and audit PyInstaller UI data."""

import hashlib
from html.parser import HTMLParser
from pathlib import Path
import re
import sys


ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / "ui"
TEXT = {".css", ".js", ".md", ".txt", ".svg", ".html", ".json", ".mjs"}
PINYIN = Path("shared/vendor/pinyin-pro.min.js")
VENDOR_SHA = "3b1a3d2047dea8185e120231cff861a218157cb2a0c14f58847d6b0014432613"
REQUIRED = (
    PINYIN, Path("shared/vendor/LICENSE.txt"), Path("shared/search.js"),
    Path("fonts/NotoSansSC-UI.woff2"), Path("fonts/OFL.txt"), Path("licenses/Motion.txt"),
    Path("shanji.ico"), Path("shanji.svg"), Path("bookmark.svg"), Path("reference.html"),
)


def content(path):
    """Ignore checkout CRLF/LF differences only. Never decode a binary font or icon."""
    raw = path.read_bytes()
    return raw.replace(b"\r\n", b"\n") if path.suffix.lower() in TEXT else raw


def digest(path):
    return hashlib.sha256(content(path)).hexdigest()


class ScriptTags(HTMLParser):
    def __init__(self):
        super().__init__()
        self.sources = []
        self.inline = []
        self.in_script = False

    def handle_starttag(self, tag, attrs):
        if tag == "script":
            self.in_script = True
            src = dict(attrs).get("src")
            if src:
                self.sources.append(src)

    def handle_data(self, data):
        if self.in_script and data.strip():
            self.inline.append(data)

    def handle_endtag(self, tag):
        if tag == "script":
            self.in_script = False


def script_tags(page):
    tags = ScriptTags()
    tags.feed(page.read_text("utf-8"))
    tags.close()
    return tags


def require_local(path, base):
    path = path.resolve()
    if not path.is_relative_to(base) or not path.is_file():
        raise RuntimeError(f"Missing or external desktop resource: {path}")
    return path


def load_order(page, injected, base):
    """Read the HTML loader and the same injection table used by Desktop.inject."""
    page = require_local(page, base)
    tags = script_tags(page)
    if tags.inline and page != base / "reference.html":
        raise RuntimeError(f"Move inline JavaScript into audited desktop scripts: {page}")
    scripts = [page.parent / src for src in tags.sources] + list(injected)
    paths = [require_local(path, base) for path in scripts]
    if len(set(paths)) != len(paths):
        raise RuntimeError("Duplicate script in desktop load order")
    return paths


def desktop_scripts():
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from shanji.desktop.web import DESKTOP_SCRIPTS, SHARED_SEARCH, URL

    injected = [SHARED_SEARCH.get(name, UI / name) for name in DESKTOP_SCRIPTS]
    scripts = load_order(Path(URL.toLocalFile()), injected, UI)
    if UI / PINYIN not in scripts or UI / "shared/search.js" not in scripts:
        raise RuntimeError("Desktop is missing the production search dependencies")
    if scripts.index(UI / PINYIN) > scripts.index(UI / "shared/search.js"):
        raise RuntimeError("Pinyin must load before project search")
    return scripts


def inventory(base):
    return {path.relative_to(base) for path in base.rglob("*") if path.is_file()}


def production_assets():
    scripts = desktop_scripts()
    files = inventory(UI)
    for path in REQUIRED:
        require_local(UI / path, UI)
    if digest(UI / PINYIN) != VENDOR_SHA:
        raise RuntimeError("Unexpected pinyin-pro distribution or license")
    license_text = content(UI / "shared/vendor/LICENSE.txt").strip()
    if not license_text or license_text not in content(UI / PINYIN):
        raise RuntimeError("Pinyin license differs from the distribution")
    for name in files:
        require_local(UI / name, UI)
        if name.suffix.lower() in {".js", ".mjs", ".cjs"} and UI / name not in scripts:
            raise RuntimeError(f"Unregistered desktop script: {name}")
    for script in scripts:
        for css in re.findall(r"""["']([\w./-]+\.css)["']""", script.read_text("utf-8")):
            require_local(UI / css, UI)
    print(f"Desktop load order: {len(scripts)} scripts, {len(files)} packaged UI files", flush=True)
    return files, scripts


def compare_assets(source, bundled, files):
    actual = inventory(bundled)
    if actual != files:
        raise RuntimeError(f"UI inventory mismatch: missing={files - actual}, unexpected={actual - files}")
    for name in sorted(files):
        if content(source / name) != content(bundled / name):
            raise RuntimeError(f"Different UI asset: {name}")


if __name__ == "__main__":
    production_assets()
