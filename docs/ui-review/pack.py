"""Produce the visual review as one local page. No network requests or app data."""
import argparse
from base64 import b64encode
from html import escape
import json
from pathlib import Path
import re


HERE = Path(__file__).resolve().parent
FONTS = HERE.parents[1] / "ui" / "fonts"
SKETCHES = ("a-cloud", "b-paper", "c-ink", "light-popup", "light-layers")


def data_url(path, mime):
    return "data:" + mime + ";base64," + b64encode(path.read_bytes()).decode("ascii")


def build():
    source = (HERE / "index.html").read_text(encoding="utf-8")
    font = data_url(FONTS / "NotoSansSC-UI.woff2", "font/woff2")
    license_text = escape((FONTS / "OFL.txt").read_text(encoding="utf-8"))
    for name in ("review.css", "specimen.css"):
        css = (HERE / name).read_text(encoding="utf-8")
        css = css.replace("../../ui/fonts/NotoSansSC-UI.woff2", font)
        source = source.replace(f'<link rel="stylesheet" href="{name}">', "<style>\n"+css+"\n</style>")
    images = {name: data_url(HERE / "sketches" / (name + ".png"), "image/png")
              for name in SKETCHES}
    for name in ("palettes.js", "specimen.js", "contrast.js", "review.js"):
        code = (HERE / name).read_text(encoding="utf-8")
        if name == "review.js":
            code = "window.SJ_SKETCHES=" + json.dumps(images) + ";\n" + code
        if "</script" in code.lower():
            raise ValueError(f"Invalid script boundary in {name}")
        source = source.replace(f'<script src="{name}"></script>', "<script>\n"+code+"\n</script>")
    source = source.replace("'self' file: ", "")
    source = source.replace("</body>", '<template id="font-license">' + license_text + "</template>\n</body>")
    if re.search(r'<(?:script src|link rel="stylesheet")', source) or "../../ui/fonts" in source:
        raise ValueError("A local dependency was not embedded")
    return source.encode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    if out.suffix.lower() != ".html" or out in {HERE / "index.html", HERE / "atlas.html"}:
        parser.error("Provide a new HTML output name")
    payload = build()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(payload)
    print(f"{out.name}  {len(payload):,} bytes")


if __name__ == "__main__":
    main()
