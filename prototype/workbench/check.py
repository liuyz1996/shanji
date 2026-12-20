"""Offline workbench acceptance checks. Only synthetic events in our own Qt view."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "docs" / "ui-review"))
from render import Stage  # noqa: E402

DOM = r"""
const one = s => document.querySelector(s);
const all = s => [...document.querySelectorAll(s)];
const visible = n => !!n && n.getClientRects().length > 0 && getComputedStyle(n).visibility !== 'hidden';
const rows = () => all('#results [data-pick]').filter(visible);
const picked = () => rows().find(n => n.getAttribute('aria-selected') === 'true');
const label = n => n?.getAttribute('aria-label') || '';
const has = (node, ...terms) => terms.every(term => label(node).includes(term));
const open = () => visible(one('#picker')) && !one('#picker').hidden;
const count = (saved, total=50) => Number(document.body.dataset.saved) === saved &&
                                Number(document.body.dataset.total) === total;
const query = one('#query'), state = document.body.dataset;
const canCreate = () => visible(one('#literal'));
const quote = () => one('#quote').textContent.trim();
"""


class Workbench:
    """Mutate the page only through user-facing controls and input events."""

    def __init__(self, stage: Stage):
        self.stage = stage
        self.passed = 0

    def js(self, code):
        return self.stage.js(DOM + code)

    def check(self, task, expression):
        if self.js("return Boolean(" + expression + ");") is not True:
            details = self.js("""
              return {variant:state.variant, scene:state.scene, saved:state.saved, total:state.total,
                pending:state.pending, open:open(), focus:document.activeElement.id, query:query?.value,
                labels:rows().slice(0,8).map(label), selected:label(picked()), literal:canCreate()};
            """)
            raise AssertionError((task, details))
        self.passed += 1
        print("OK", task, flush=True)

    def click(self, selector):
        self.js("one(" + json.dumps(selector) + ").click()")
        QTest.qWait(125)

    def search(self, text):
        self.js("query.focus();query.value=" + json.dumps(text) + """;query.dispatchEvent(
          new Event('input', {bubbles:true}));""")
        QTest.qWait(80)

    def key(self, code):
        QTest.keyClick(self.stage.view.focusProxy(), code)
        QTest.qWait(140)

    def capture(self):
        self.click('[data-sample="0"]')
        self.check("return to original sample", """
          open() && query===document.activeElement && !query.value && quote().includes('12V')
        """)

    def activate(self, variant):
        self.click('#resetDemo')
        if self.js("return visible(one('#confirm'))"):
            self.click('#confirmReset')
        if self.js("return state.variant") != variant:
            self.click('#variant' + variant)
        if not self.js("return open()"):
            self.capture()
        self.check(variant + " initial state",
                   f"state.variant==='{variant}' && state.scene==='chat' && count(0) && state.pending==='1'")

    def switching(self):
        self.check("initial source, 50 projects, 3 pinned + 3 recent", """
          state.variant==='A' && state.scene==='chat' && open() && state.pending==='1' &&
          quote().includes('12V') && count(0) && query===document.activeElement &&
          rows().length===6 && new Set(rows().map(n=>n.dataset.pick)).size===6
        """)
        initial = self.js("return quote()")
        self.search("宏达商务")
        for variant in "BCA":
            self.click('#variant'+variant)
            self.check("switch to "+variant+" keeps selection and search", f"""
              state.variant==='{variant}' && state.scene==='chat' && open() &&
              quote()==={json.dumps(initial)} && query.value==='宏达商务' && count(0)
            """)

    def record(self, category):
        self.click('#openRecords')
        self.check("selected category and source", """
          visible(one('#records')) && all('#records [data-record]').some(row =>
            row.textContent.includes('12V') && row.textContent.includes('宏达') &&
            row.textContent.includes(%s))
        """ % json.dumps(category))
        self.click('#recordsClose')

    def normal(self, variant):
        self.activate(variant)
        self.search("宏达商务")
        self.check(variant+" exact match", """
          has(picked(),'宏达','商务') && !canCreate() && count(0)
        """)
        self.key(Qt.Key_Return)
        self.check("one Enter files the sample", "count(1) && one('#picker').hidden")
        self.record("商务")
        self.capture()
        QTest.keyClicks(self.stage.view.focusProxy(), "018")
        QTest.qWait(150)
        self.check("Qt numeric input", """
          query.value==='018' && rows().some(n=>(label(n)+n.textContent).includes('018'))
        """)
        self.key(Qt.Key_Escape)
        self.check("Esc does not save", "one('#picker').hidden && count(1)")
        self.capture()
        QTest.keyClicks(self.stage.view.focusProxy(), "hdsw")
        QTest.qWait(150)
        self.check("ambiguous acronym shows both customers", """
          rows().some(n=>has(n,'宏达','商务')) && rows().some(n=>has(n,'恒大','商务')) &&
          !canCreate() && !!picked()
        """)
        previous = self.js("return picked().dataset.pick")
        self.key(Qt.Key_Down)
        self.check("keyboard moves highlight", f"!!picked() && picked().dataset.pick!=={json.dumps(previous)}")
        self.click('#cancel')
        self.check("Cancel does not save", "one('#picker').hidden && count(1)")

    def alternatives(self, variant):
        self.activate(variant)
        self.search("宏达商物")
        self.check(variant+" fuzzy proposes both paths", """
          rows().some(n=>has(n,'宏达','商务')) && canCreate() &&
          one('#literal').textContent.includes('商物')
        """)
        self.key(Qt.Key_Tab)
        self.check("Tab corrects without filing", """
          open() && count(0) && visible(one('#scope')) && one('#scope').textContent.includes('宏达') &&
          query.value==='商务' && has(picked(),'宏达','商务') && !canCreate()
        """)
        self.key(Qt.Key_Return)
        self.check("Enter uses accepted choice", "one('#picker').hidden && count(1)")
        self.record("商务")
        self.capture()
        self.search("宏达商物")
        self.key(Qt.Key_Return)
        self.check("direct Enter preserves literal spelling", "one('#picker').hidden && count(2,51)")
        self.record("商物")
        self.capture()
        self.search("宏达商物")
        self.check("literal project now wins", "has(picked(),'宏达','商物') && !canCreate()")
        self.key(Qt.Key_Return)
        self.check("reuse without duplicate", "one('#picker').hidden && count(3,51)")

    def new_category(self, variant):
        self.activate(variant)
        self.search("宏达法务")
        self.js("""
          const enter = options => query.dispatchEvent(new KeyboardEvent('keydown',
            {key:'Enter',code:'Enter',bubbles:true,cancelable:true,...options}));
          query.dispatchEvent(new CompositionEvent('compositionstart',{bubbles:true}));
          enter({isComposing:true});
          query.dispatchEvent(new CompositionEvent('compositionend',{bubbles:true}));
          enter({keyCode:229});
          enter({repeat:true});
        """)
        self.check(variant+" composition and repeat do not file",
                   "open() && count(0) && query.value==='宏达法务' && state.pending==='1'")
        self.key(Qt.Key_Return)
        self.check("one Enter creates and files", "one('#picker').hidden && count(1,51)")
        self.click('#undo')
        self.check("undo new category and its only record", "count(0)")
        self.capture()
        self.search("宏达法务")
        self.key(Qt.Key_Escape)
        self.check("cancel a new name", "one('#picker').hidden && count(0)")

    def batch(self):
        self.activate("C")
        self.click('[data-sample="1"]')
        self.check("C two pending items", "count(0) && open() && state.pending==='2'")
        self.search("宏达商务")
        self.key(Qt.Key_Return)
        self.check("C single Enter accepts both", "one('#picker').hidden && count(2)")
        self.click('#undo')
        self.check("C undo is atomic", "count(0)")

    def sources(self):
        self.activate("A")
        self.click('#cancel')
        for scene in ("mail", "files", "chat", "doc"):
            self.click('#scene-' + scene)
            self.check("switch to " + scene, f"state.scene==='{scene}' && count(0)")
        self.check("document editor focused",
                   "visible(one('#draft')) && document.activeElement===one('#draft')")
        self.click('#scene-chat')
        self.capture()
        self.click('#compare')
        self.check("three comparison entry points", """
          visible(one('#comparison')) && all('#comparison [data-try]').filter(visible).length===3
        """)
        self.click('#comparison [data-try]')
        self.check("comparison returns to demo", "!visible(one('#comparison'))")

    def layout(self):
        for width in (320, 375, 768, 1024, 1366):
            self.stage.ready(width, 800)
            for variant in "ABC":
                self.activate(variant)
                for term in ("", "宏达商物", "宏达法务"):
                    self.search(term)
                    self.check(f"{width}px {variant} {term or 'initial'}", """
                      open() && document.documentElement.scrollWidth <= innerWidth+1 &&
                      [one('#picker'),query].every(el=>{
                        const rect=el.getBoundingClientRect();
                        return rect.width>0 && rect.left>=-1 && rect.right<=innerWidth+1 &&
                          el.scrollWidth<=el.clientWidth+1;
                      })
                    """)
                self.key(Qt.Key_Escape)
                self.click('#scene-doc')
                self.check(f"{width}px {variant} editor", """
                  visible(one('#draft')) && document.documentElement.scrollWidth<=innerWidth+1 &&
                  one('#draft').scrollWidth<=one('#draft').clientWidth+1
                """)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('html', nargs='?', type=Path, default=HERE/'index.html')
    args = parser.parse_args()
    if not args.html.is_file():
        parser.error(f"HTML file not found: {args.html}")
    with TemporaryDirectory(prefix="ShanjiWorkbench-") as folder:
        os.environ.update(LOCALAPPDATA=folder, APPDATA=folder)
        app = QApplication([])
        stage = Stage(args.html, 1280, 800, offscreen=True)
        try:
            probe = Workbench(stage)
            probe.switching()
            for variant in "ABC":
                probe.normal(variant)
                probe.alternatives(variant)
                probe.new_category(variant)
            probe.batch()
            probe.sources()
            probe.layout()
            stage.assert_clean()
            print(probe.passed, "checks passed")
        finally:
            stage.close()
            app.processEvents()


if __name__ == "__main__":
    main()
