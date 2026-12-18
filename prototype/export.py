"""Package the review prototype as one offline HTML file, including the font license."""

import base64
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
UI = HERE.parent / "ui"


def data_url(file, mime):
    return f"data:{mime};base64," + base64.b64encode(file.read_bytes()).decode("ascii")


def render_page():
    html = (HERE / "index.html").read_text(encoding="utf-8")
    script = (HERE / "demo.js").read_text(encoding="utf-8")
    logo = data_url(UI / "shanji.svg", "image/svg+xml")
    font = data_url(UI / "fonts" / "NotoSansSC-UI.woff2", "font/woff2")
    license_text = (UI / "fonts" / "OFL.txt").read_text(encoding="utf-8")

    def inline_style(match):
        path = (HERE / match.group(1)).resolve()
        if not path.is_relative_to(HERE.parent) or path.suffix != ".css":
            raise ValueError("Unexpected style source")
        css = path.read_text(encoding="utf-8")
        css = css.replace('url("fonts/NotoSansSC-UI.woff2")', f'url("{font}")')
        css = css.replace('url("shanji.svg")', f'url("{logo}")')
        return f"<style>\n{css}\n</style>"

    html = re.sub(r'<link rel="stylesheet" href="([^"]+)">', inline_style, html)
    html = html.replace(
        '<script src="demo.js"></script>', f"<script>\n{script}\n</script>"
    )
    html = html.replace("../ui/shanji.svg", logo)
    return html.replace(
        "</body>", f'<template id="font-license">{license_text}</template>\n</body>'
    )


if __name__ == "__main__":
    (HERE / "standalone.html").write_text(render_page(), encoding="utf-8", newline="\n")
