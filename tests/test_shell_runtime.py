"""Regression checks for the desktop entry point and its local assets."""

from html.parser import HTMLParser
from pathlib import Path
import unittest

from shanji.desktop.web import UI, URL


class ShellMarkup(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []
        self.scripts = []
        self.styles = []
        self.inline = []
        self.in_script = False

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if "id" in fields:
            self.ids.append(fields["id"])
        self.inline.extend(key for key in fields if key.startswith("on"))
        if tag == "script":
            self.scripts.append(fields)
            self.in_script = True
        if tag == "link" and fields.get("rel") == "stylesheet":
            self.styles.append(fields.get("href"))

    def handle_data(self, data):
        if self.in_script and data.strip():
            self.inline.append(data)

    def handle_endtag(self, tag):
        if tag == "script":
            self.in_script = False


class DesktopShell(unittest.TestCase):
    def setUp(self):
        self.page = Path(URL.toLocalFile())
        self.assertEqual(self.page, UI / "shell.html")
        self.markup = ShellMarkup()
        self.markup.feed(self.page.read_text(encoding="utf-8"))
        self.markup.close()

    def test_local_scripts_and_styles(self):
        self.assertFalse(self.markup.inline)
        self.assertTrue(self.markup.scripts)
        scripts = []
        for tag in self.markup.scripts:
            self.assertEqual(set(tag), {"src"})
            self.assertRegex(tag["src"], r"^core/[a-zA-Z0-9_-]+\.js$")
            scripts.append(UI / tag["src"])
        self.assertCountEqual(scripts, (UI / "core").glob("*.js"))
        self.assertEqual(self.markup.styles, ["core/base.css", "core/panel.css"])
        for href in self.markup.styles:
            self.assertTrue((UI / href).is_file(), href)

    def test_no_demo_surface_or_capture_handlers(self):
        ids = set(self.markup.ids)
        self.assertEqual(len(ids), len(self.markup.ids))
        self.assertTrue({"shelf", "drop", "popup", "list", "toast", "quick"} <= ids)
        self.assertFalse({"wall", "desk", "sim", "samples", "dateBox", "edge"} & ids)
        source = "\n".join(
            path.read_text(encoding="utf-8") for path in (UI / "core").glob("*.js")
        )
        for token in ("localStorage", "seedProjects", "seedTasks", "drawAgenda", "showScene"):
            self.assertNotIn(token, source)
        self.assertNotRegex(source, r"""addEventListener\(\s*['"]copy['"]""")
        self.assertIn("Lucide Icons and Contributors", source)
        self.assertIn("Cole Bemis", source)
