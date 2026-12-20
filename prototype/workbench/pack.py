"""Build a standalone workbench. Uses existing font and search sources read-only."""
import argparse
from base64 import b64encode
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
QUICK = HERE.parent / "quickpick"
FONT = HERE.parents[1] / "ui/fonts"


def build():
    template = (HERE / "shell.html.in").read_text(encoding="utf-8")
    style = "\n".join((HERE / name).read_text(encoding="utf-8") for name in ("workbench.css","annotations.css"))
    font = b64encode((FONT / "NotoSansSC-UI.woff2").read_bytes()).decode("ascii")
    style = style.replace("FONT_URL", "data:font/woff2;base64," + font)
    scripts = [QUICK / "vendor/pinyin-pro.min.js", QUICK / "search.js"]
    scripts.extend(HERE / js for js in ("fixtures.js", "art.js", "model.js", "annotations.js", "app.js"))
    modules = "\n;\n".join(p.read_text(encoding="utf-8") for p in scripts)
    if "</script" in modules.lower() or "</style" in style.lower():
        raise ValueError("Invalid inline code boundary")
    notice = escape((FONT / "OFL.txt").read_text(encoding="utf-8"))
    page = template.replace("/*APP_STYLES*/", style).replace("/*APP_CODE*/",modules)
    return page.replace("</body>",'<template id="fontLicense">'+notice+'</template>\n</body>').encode("utf-8")


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target",type=Path,nargs="?",default=HERE/"index.html")
    target=parser.parse_args().target
    if target.suffix.lower()!=".html":
        parser.error("Provide an HTML destination")
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_bytes(build())
    print(target.name,target.stat().st_size,"bytes")
