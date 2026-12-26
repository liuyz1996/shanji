"""Render the curated review documents as one offline, searchable HTML page."""
from html import escape
from pathlib import Path
import re

import markdown


ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
CHAPTERS = [
    ("v0.8.1 桌面端", [
        ("17-desktop", "悬浮窗口与右键收取"),
        ("18-desktop-tests", "桌面端验收与架构"),
    ]),
    ("v0.7.0 同键收藏", [
        ("15-same-key-images", "快捷收取与图片预览"),
        ("16-usability", "电脑易用性测试"),
    ]),
    ("v0.6.0 手动收集", [
        ("09-collection", "收集与文件关联"),
        ("14-validation", "v0.6.0 验收"),
    ]),
    ("后续阶段 · 设计原型", [
        ("10-batch", "批量核对与总结"),
        ("11-writing", "Markdown 与插图"),
        ("12-assistant", "桌面辅助"),
        ("13-addins", "表格和演示"),
    ]),
    ("v0.5.0 设计记录", [
        ("00-baseline", "原有问题与图标"),
        ("01-product", "产品评审与竞品"),
        ("02-ui", "界面与交互设计"),
        ("03-prototype", "HTML 原型"),
    ]),
    ("架构与实现", [
        ("04-architecture", "客户端架构"),
        ("04-engineering-standard", "开发规范"),
        ("05a-quality", "质量检查"),
        ("05b-batch", "收纳前核对"),
        ("05c-discovery", "回查和待整理"),
        ("05d-dates", "待办日期"),
    ]),
    ("验证与交付", [
        ("06-plan", "验收计划"),
        ("06-review", "问题与修复"),
        ("06-usability", "实际操作路径"),
        ("06-bundle", "Windows 运行包"),
        ("06-test", "首轮测试结果"),
        ("07-first-pass", "原型首轮审查"),
        ("07-fixes", "对照回补"),
        ("07-results", "旧版最终验收"),
        ("07-parity", "原型逐项对照"),
    ]),
]
SLUGS = {slug for _, chapters in CHAPTERS for slug, _ in chapters}


def link(match):
    path = match[1]
    if path.startswith(("https://", "http://")):
        return f'href="{path}" target="_blank" rel="noopener noreferrer"'
    if path.endswith(".md") and path[:-3] in SLUGS:
        return f'href="#s-{path[:-3]}"'
    if path.startswith("../") and not path.startswith(("../prototype/", "../docs/")):
        return f'href="https://github.com/liuyz1996/shanji/blob/main/{path[3:]}"'
    return match[0]


def diagram(match):
    kind = match[1].splitlines()[0].strip().split()[0]
    fragments = {
        "flowchart": "architecture",
        "sequenceDiagram": "sequence",
    }
    path = DOCS / "design" / f"{fragments[kind]}.html"
    drawing = path.read_text(encoding="utf-8")
    original = escape(match[1])
    return (f"\n\n{drawing.strip()}\n\n"
            f"<details><summary>查看 Mermaid 源图</summary><pre>{original}</pre></details>\n\n")


def chapter(slug):
    source = (DOCS / f"{slug}.md").read_text(encoding="utf-8")
    source = re.sub(r"\x60{3}mermaid\n(.*?)\x60{3}", diagram, source, flags=re.S)
    body = markdown.markdown(source, extensions=["tables", "fenced_code", "sane_lists"])
    body = re.sub(r'href="([^"]+)"', link, body)
    body = body.replace("<table>", '<div class="table-scroll"><table>').replace(
        "</table>", "</table></div>"
    )
    return f'<article id="s-{slug}">\n{body}\n</article>'


def main():
    parts, menu = [], []
    for title, chapters in CHAPTERS:
        menu.append(f'<h2>{title}</h2>')
        for slug, label in chapters:
            menu.append(f'<a href="#s-{slug}">{label}</a>')
            parts.append(chapter(slug))
    html = (ROOT / "tools" / "reader.tpl").read_text(encoding="utf-8")
    html = html.replace("<!-- CHAPTERS -->", "\n".join(menu))
    html = html.replace("<!-- DOCUMENTS -->", "\n".join(parts))
    (DOCS / "index.html").write_bytes(html.replace("\r\n", "\n").encode("utf-8"))
    print(f"Rendered {len(parts)} chapters")


if __name__ == "__main__":
    main()
