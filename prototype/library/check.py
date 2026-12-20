"""Regression checks for the standalone library prototype, using only demo data."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import monotonic

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "docs" / "ui-review"))
from render import Stage  # noqa: E402

DOM = r"""
const one = selector => document.querySelector(selector);
const visible = el => !!el && el.getClientRects().length > 0 &&
    getComputedStyle(el).visibility !== 'hidden';
const shown = selector => visible(one(selector));
const nodes = selector => Array.from(document.querySelectorAll(selector)).filter(visible);
const state = document.body.dataset;
const items = nodes('#items [data-item]');
const search = one('#librarySearch'), query = one('#capQuery');
const opened = shown('#capture'), manager = shown('#manager');
const total = Number(state.total);
const text = el => (el.innerText || '') + ' ' + (el.getAttribute('aria-label') || '');
const volts = el => /12\s*V/i.test(text(el));
"""


class Library:
    def __init__(self, stage: Stage):
        self.stage = stage
        self.passed = 0

    def js(self, code):
        return self.stage.js(DOM + code)

    def check(self, name, condition):
        end = monotonic() + 1.5
        while self.js("return Boolean(" + condition + ")") is not True:
            if monotonic() >= end:
                diagnostics = self.js("""
                    return {state:state.state, mode:state.mode, view:state.view, total,
                      manager, opened, focus:document.activeElement.id,
                      rows:items.length, picks:nodes('#capture [data-pick]').length,
                      search:search?.value, query:query?.value};
                """)
                raise AssertionError((name, diagnostics))
            QTest.qWait(40)
        self.passed += 1
        print("OK", name, flush=True)

    def click(self, selector):
        self.js(f"""
            const el = nodes({json.dumps(selector)})[0];
            if (!el || el.disabled) throw Error('Unavailable: '+{json.dumps(selector)});
            el.click();
        """)
        QTest.qWait(120)

    def input(self, selector, value):
        self.js(f"""
            const el = one({json.dumps(selector)});
            if (!visible(el) || el.disabled) throw Error('Input not available');
            el.focus();
            el.value = {json.dumps(value)};
            el.dispatchEvent(new Event('input', {{bubbles:true}}));
        """)
        QTest.qWait(180)

    def key(self, key):
        QTest.keyClick(self.stage.view.focusProxy(), key)
        QTest.qWait(160)

    def alt_sample(self):
        # Hit-test inside our own offscreen viewport before sending Qt events.
        point = self.js("""
            const el = one('[data-sample="0"]');
            const r = el.getBoundingClientRect();
            const x = Math.round(r.left+r.width/2), y = Math.round(r.top+r.height/2);
            if(!el.contains(document.elementFromPoint(x,y))) return null;
            return [x,y];
        """)
        if not point:
            raise AssertionError("WeChat sample is not reachable with the manager hidden")
        QTest.mouseClick(self.stage.view.focusProxy(), Qt.LeftButton, Qt.AltModifier,
                         QPoint(*point))
        QTest.qWait(180)

    def manager(self):
        self.check("manager opens independently", """
            state.state==='shown' && manager && !opened && one('#capture').hidden &&
            total>=20 && items.length && shown('#librarySearch')
        """)
        self.initial = self.js("return total")
        for view in ("list", "grid", "columns", "list"):
            self.click(f'#manager [data-view="{view}"]')
            self.check("view " + view, f"""
                state.view==='{view}' && items.length && !opened && total==={self.initial}
            """)
        self.click("#items [data-item]")
        self.check("item details", "shown('#preview') && text(one('#preview')).trim().length>0")
        pin = self.js("return one('#pinManager').getAttribute('aria-pressed')")
        for expected in ("false" if pin == "true" else "true", pin):
            self.click("#pinManager")
            self.check(f"pin {expected}", f"""
                one('#pinManager').getAttribute('aria-pressed')==='{expected}' && manager
            """)
        self.click('#manager [data-nav="all"]')
        self.input("#librarySearch", "不存在的测试词XQ98765")
        self.check("empty search hides unrelated records", f"!items.length && total==={self.initial}")
        self.input("#librarySearch", "")
        self.check("clearing search restores records", "items.length>0")
        self.input("#librarySearch", "12V")
        self.previous = self.js("return items.map(i=>i.dataset.item)")

    def window(self, state, count, capture=False):
        conditions = {
            "shown": "manager",
            "hidden": "!manager",
            "edge": "shown('#edgeTab')",
        }
        self.check(f"{state}, capture={capture}, total={count}", f"""
            state.state==='{state}' && {conditions[state]} && total==={count} &&
            opened==={json.dumps(capture)} && search.value==='12V'
        """)

    def launch(self, state, count, trigger="#launchCapture"):
        if trigger == "alt":
            self.alt_sample()
        else:
            self.click(trigger)
        self.window(state, count, True)
        if self.js("return state.mode") != "type":
            self.click('#capture [data-mode="type"]')
        self.check("capture is ready for typing", """
            state.mode==='type' && visible(query) && query===document.activeElement &&
            !query.value && volts(one('#capture'))
        """)

    def fuzzy(self):
        self.input("#capQuery", "宏达商物")
        self.check("offer corrected match and literal creation", """
            shown('#capCreate') && nodes('#capture [data-pick]').some(el=>text(el).includes('商务'))
        """)

    def workflows(self):
        count = self.initial
        self.launch("shown", count)
        self.key(Qt.Key_Escape)
        self.window("shown", count)
        self.launch("shown", count)
        self.fuzzy()
        self.key(Qt.Key_Tab)
        self.window("shown", count, True)
        self.check("Tab accepts spelling only", """
            !shown('#capCreate') && (query.value.includes('商务') ||
                (shown('#capScope') && text(one('#capScope')).includes('商务')))
        """)
        self.key(Qt.Key_Return)
        count += 1
        self.window("shown", count)
        self.check("new capture appears in active search", f"""
            items.some(el=>volts(el) && !{json.dumps(self.previous)}.includes(el.dataset.item))
        """)
        self.click('#tree [data-project="7"]')
        self.check("corrected record belongs to 宏达商务", f"""
            items.some(el=>volts(el) && !{json.dumps(self.previous)}.includes(el.dataset.item))
        """)
        self.click('#manager [data-nav="all"]')
        self.input("#librarySearch", "12V")
        self.click("#hideManager")
        self.window("hidden", count)
        self.launch("hidden", count, '[data-sample="0"]')
        self.click("#capCancel")
        self.window("hidden", count)
        self.launch("hidden", count, "alt")
        self.fuzzy()
        self.key(Qt.Key_Return)
        count += 1
        self.window("hidden", count)
        self.click("#showManager")
        self.window("shown", count)
        self.check("direct Enter keeps literal spelling", """
            nodes('#tree [data-project]').some(el=>text(el).includes('商物')) ||
            items.some(el=>volts(el) && text(el).includes('商物'))
        """)
        self.click('#manager [data-nav="inbox"]')
        self.input("#librarySearch", "12V")
        inbox = self.js("return items.map(i=>i.dataset.item)")
        self.click("#dockManager")
        self.window("edge", count)
        self.launch("edge", count)
        self.click("#capUnsorted")
        count += 1
        self.window("edge", count)
        self.click("#edgeTab")
        self.window("shown", count)
        self.check("inbox receives new unsorted record", f"""
            items.some(el=>volts(el) && !{json.dumps(inbox)}.includes(el.dataset.item))
        """)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("html", nargs="?", type=Path, default=HERE / "index.html")
    args = parser.parse_args()
    if not args.html.is_file():
        parser.error(f"HTML file not found: {args.html}")
    with TemporaryDirectory(prefix="ShanjiLibrary-") as folder:
        os.environ.update(LOCALAPPDATA=folder, APPDATA=folder, TEMP=folder, TMP=folder)
        app = QApplication([])
        stage = Stage(args.html, 1440, 900, offscreen=True)
        try:
            probe = Library(stage)
            probe.manager()
            probe.workflows()
            stage.assert_clean()
            print(probe.passed, "checks passed")
        finally:
            stage.close()
            app.processEvents()


if __name__ == "__main__":
    main()
