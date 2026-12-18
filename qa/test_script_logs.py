"""Exercise native WebEngine exception paths using only synthetic data."""
from PySide6.QtTest import QTest

from qa.surface import SurfaceHarness


class ScriptLogs(SurfaceHarness):
    def test_error_locations_and_privacy(self):
        with self.assertLogs("shanji.desktop.web", "WARNING") as events:
            self.window.page.inject_scripts([
                ("navigation.js", "window.qaFail = function privateMarker() {\n"
                                  "  throw new TypeError('privateMarker');\n};"),
                ("workspace.js", "setTimeout(() => window.qaFail(), 1);\n"
                                 "Promise.reject(new RangeError('privateMarker'));\n"
                                 "console.warn('TypographyFontError');\n"
                                 "console.warn('TypographyStyleError');"),
                ("importing.js", "const qaInvalidExpression = ;"),
            ])
            for _ in range(100):
                QTest.qWait(20)
                if len(events.output) >= 5:
                    break
        text = "\n".join(events.output)
        self.assertIn("kind=runtime category=TypeError stack=navigation.js:2:", text)
        self.assertIn(" <- workspace.js:1:", text)
        self.assertIn("kind=promise category=RangeError stack=workspace.js:2:", text)
        self.assertIn("category=SyntaxError stack=importing.js:1:", text)
        self.assertIn("line=3 category=TypographyFontError file=workspace.js", text)
        self.assertIn("line=4 category=TypographyStyleError file=workspace.js", text)
        self.assertNotIn("privateMarker", text)
        self.assertNotIn("file://", text)

    def test_spoofed_frames_and_categories_are_filtered(self):
        page = self.window.page
        level = page.JavaScriptConsoleMessageLevel.ErrorMessageLevel
        with self.assertLogs("shanji.desktop.web", "ERROR") as events:
            for message in (
                "SJERR|runtime|privateMarker|desktop.js:9:4,privateMarker.js:1:2,config.js:1234567:1",
                "SJERR|privateMarker|Error|desktop.js:1:2",
                "TypeError: privateMarker",
                "privateMarker",
            ):
                page.javaScriptConsoleMessage(level, message, 17, "file:///privateMarker/desktop.js")
        text = "\n".join(events.output)
        self.assertIn("kind=runtime category=other stack=desktop.js:9:4", text)
        self.assertIn("category=TypeError file=unknown", text)
        self.assertNotIn("privateMarker", text)
        self.assertNotIn("1234567", text)
        with self.assertRaises(ValueError):
            page.inject_scripts([("privateMarker.js", "")])
