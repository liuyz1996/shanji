"""Capture equivalent states from the frozen HTML and a private Qt desktop workspace."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from PySide6.QtCore import QPoint, QRect, Qt, QUrl
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
from PySide6.QtWebEngineWidgets import QWebEngineView

from qa.sample_flows import DESKTOP_SAMPLE, prepared_draft
from qa.surface import SurfaceHarness

BASELINE = Path(__file__).resolve().parents[1] / "prototype/standalone.html"
EXPECTED_SHA = "b08119f17c003d4ff699662cbd64a85b003e9c2af650b9ab2f35c4612cfe9fe5"

# Coordinates are local to the visible panel, independent of the OS origin.
MEASURE = """
  const panel=el(%s).getBoundingClientRect();
  const box=(node,base)=>{
    const r=node.getBoundingClientRect();
    return [r.x-base.x,r.y-base.y,r.width,r.height].map(Math.round);
  };
  const controls={};
  for(const [key,selector] of Object.entries(%s)) {
    const n=el(selector);
    if(!n) throw Error('Missing '+key);
    const r=n.getBoundingClientRect(),style=getComputedStyle(n);
    const target=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);
    controls[key]={box:box(n,panel), font:style.fontSize, color:style.color,
      hit:n.contains(target), label:(n.value||n.textContent||'').trim().slice(0,48)};
  }
  return {bounds:[panel.x,panel.y,panel.width,panel.height].map(Math.round),controls};
"""

# Date is frozen inside the two disposable pages only, for repeatable screenshots.
CLOCK = """
  const RealDate=window.Date;
  window.Date=class extends RealDate {
    constructor(...args){super(...(args.length?args:[2026,11,18,9,30]));}
  };
"""


class Compare(SurfaceHarness):
    destination: Path

    def setUp(self):
        super().setUp()
        self.assertEqual(hashlib.sha256(BASELINE.read_bytes()).hexdigest(), EXPECTED_SHA)
        self.preview = QWebEngineView()
        self.addCleanup(self.preview.deleteLater)
        self.addCleanup(self.preview.close)
        self.profile = QWebEngineProfile(self.preview)
        self.preview.setPage(QWebEnginePage(self.profile, self.preview))
        self.preview.setWindowFlag(Qt.WindowTransparentForInput, True)
        self.preview.setAttribute(Qt.WA_ShowWithoutActivating)
        self.preview.setWindowOpacity(0)
        self.preview.resize(1280, 816)
        spy = QSignalSpy(self.preview.loadFinished)
        self.preview.show()
        self.preview.load(QUrl.fromLocalFile(str(BASELINE)))
        self.assertTrue(spy.wait(15000) and spy.at(0)[0])
        QTest.qWait(500)
        self.assertAlmostEqual(self.window.devicePixelRatioF(), self.preview.devicePixelRatioF())
        self.measurements = {}
        self.js(DESKTOP_SAMPLE)

    def html(self, code):
        with patch.object(self, "window", SimpleNamespace(page=self.preview.page())):
            return self.js(code)

    def capture(self, name, desktop, selectors):
        label = 'qt' if desktop else 'html'
        index = int(desktop)
        controls = {key: pair[index] if isinstance(pair, tuple) else pair
                    for key, pair in selectors.items()}
        read = self.js if desktop else self.html
        root = '#shelf' if desktop else '#panel'
        result = read(MEASURE % (json.dumps(root), json.dumps(controls)))
        x, y, width, height = result.pop('bounds')
        result["size"] = [width, height]
        parent = self.window if desktop else self.preview
        start = QPoint(x, y)
        if desktop:
            start = self.window.view.mapTo(parent, start)
        image = parent.grab(QRect(start.x(), start.y(), width, height))
        self.assertFalse(image.isNull())
        result["ratio"] = image.devicePixelRatioF()
        self.assertTrue(image.save(str(self.destination / f"{name}-{label}.png")))
        return result

    def pair(self, name, controls, labels=()):
        QTest.qWait(300)
        web = self.capture(name, False, controls)
        qt = self.capture(name, True, controls)
        size = [372, 436] if name.startswith("F1") else [356, 572]
        self.assertEqual(web['size'], size)
        self.assertEqual(qt['size'], size)
        for key, item in qt["controls"].items():
            self.assertTrue(item["hit"], (name, key, "desktop center not reachable"))
        for key in labels:
            self.assertEqual(web['controls'][key]['label'], qt['controls'][key]['label'], key)
        self.measurements[name] = {"html": web, "qt": qt}
        print(name, size, 'labels', list(labels), flush=True)


    def check_batch(self):
        self.js(prepared_draft(self.store) + "click('#drop summary')")
        self.html("click('#batch summary')")
        common = {
            "summary": ".sj-review summary", "review": ".sj-review",
            "first": ".sj-entry", "remove": ".sj-remove",
            "secondLabel": ".sj-entry:nth-child(2) .sj-label",
            "query": ("#finder input", "#drop .fsearch input"),
            "purpose": '[data-to="1"][data-mode="1"]',
            "third": '[data-to="2"][data-mode="1"]',
            "footer": ("#foot", "#drop .ffoot"),
        }
        self.pair("F1", common, ("summary", "secondLabel", "purpose"))
        for page in (self.html, self.js):
            self.assertEqual(page("""
              click('.sj-entry:nth-child(2) .sj-remove');
              return [...document.querySelectorAll('.sj-size')].map(n=>n.dataset.size);
            """), ["248 KB", "620 KB"])
        self.pair("F1-undo", {**common, "undo": ".sj-undo"}, ("summary", "undo", "secondLabel"))
        for page in (self.html, self.js):
            self.assertEqual(page("click('.sj-undo');return document.querySelectorAll('.sj-entry').length"), 3)
            page("click('.sj-entry:nth-child(2) .sj-remove');click('[data-to=\"1\"][data-mode=\"1\"]')")
        self.assertTrue(self.flush())
        self.assertTrue(self.html("""
          return el('#list').innerText.includes('248 KB') && !el('#list').innerText.includes('176 KB');
        """))
        copies = [row for row in self.store.data['items'] if row.get('sourceRef')]
        self.assertEqual(len(copies), 2)
        self.assertCountEqual([self.store.references.source(row["sourceRef"]).stat().st_size for row in copies],
                              [248 * 1024, 620 * 1024])
        self.assertTrue(all(row["todo"] and row["p"] == 1 and '蓝底' in row["captureNote"] for row in copies))
        self.html("click('[data-scene=find]')")
        self.js("click('#find');input('#search input','蓝底')")
        for page in (self.html, self.js):
            self.assertEqual(page("return document.querySelectorAll('.sj-hit mark').length"), 3)
        # Restore the same six comparison records to keep each scene independent.
        self.html("click('#reset')")
        self.js(DESKTOP_SAMPLE)

    def check_search(self):
        self.html("click('[data-scene=find]')")
        self.js("click('#find');input('#search input','蓝底')")
        self.pair("F2", {
            "search": ("#recordSearch input", "#search input"),
            "scope": ("[data-cmd=expand]", "#searchAllProjects"),
            "hit": ".sj-hit", "highlight": ".sj-hit mark",
            "inbox": "#inboxEntry", "badge": ".sj-badge",
            "bar": (".panelnav", "#shelf nav"),
            "footer": ("#entry", "#quick"),
        }, ("search", "scope", "highlight", "badge"))
        self.html("click('[data-cmd=expand]')")
        self.js("click('#searchAllProjects')")
        for page in (self.html, self.js):
            self.assertEqual(page("return document.querySelectorAll('.sj-hit mark').length"), 2)
            page("click('.sj-hit')")
        self.assertTrue(self.html("return el('#dialog').textContent.includes('请保留上一版的蓝底。')"))
        self.assertTrue(self.js("return popup.textContent.includes('请保留上一版的蓝底。')"))
        self.pair("F2-detail", {
            "dialog": ("#dialog", "#popup"),
            "note": ("#dialog .note", "#popup .capture-note"),
            "move": ("#dialog [data-cmd=move]", "#moveAttachment"),
            "convert": ("#dialog [data-cmd=makeTask]", "#taskAttachment"),
        }, ("note", "move", "convert"))
        self.html("click('#dialog [data-cmd=makeTask]')")
        self.js("click('#taskAttachment')")
        for page in (self.html, self.js):
            self.assertTrue(page("return el('#titleTask').value.includes('上一版封面.pdf')"))
        self.assertTrue(self.flush())
        self.assertEqual(len(self.store.data["items"]), 6)
        self.html("click('#dialog [data-cmd=close]')")
        self.js("click('#dismiss')")
        self.html("click('#reset')")
        self.js(DESKTOP_SAMPLE)

    def check_queue(self):
        self.html("click('[data-scene=inbox]');click('[data-cmd=options]')")
        self.js("selectP(-1);go(0);click('#pin')")
        self.pair("F3-menu", {
            "queue": ("#dialog [data-cmd=queue]", "#menuInbox"),
        })
        self.html("click('#dialog [data-cmd=queue]')")
        self.js("click('#menuInbox')")
        self.pair("F3", {
            "dialog": ("#dialog", "#popup"), "queue": ".sj-queue",
            "route": ".sj-route", "action": ".sj-action",
            "secondLabel": ".sj-route:nth-child(2) .sj-label span",
            "inbox": "#inboxEntry", "badge": ".sj-badge",
        }, ("action", "secondLabel", "badge"))
        self.html("click('.sj-route');click('[data-to=\"0\"]')")
        self.js("click('.sj-route');click('#projectChooser [data-to=\"0\"]')")
        for page in (self.html, self.js):
            self.assertEqual(page("return el('.sj-badge').textContent"), '1')
        self.html("click('#notice [data-cmd=undo]')")
        self.js("click('#toast button')")
        for page in (self.html, self.js):
            self.assertEqual(page("return el('.sj-badge').textContent"), '2')

    def check_task(self):
        self.html(CLOCK + "click('[data-scene=task]');click('[data-date=tomorrow]')")
        self.js(CLOCK + "go(1);detail(items[2]);click('[data-date=tomorrow]')")
        self.pair("F4", {
            "dialog": ("#dialog", "#popup"), "title": "#titleTask",
            "project": ("#taskProject", "#epPick"), "dateInput": "#ed",
            "dates": ".sj-dates", "tomorrow": "[data-date=tomorrow]",
            "clear": "[data-date=clear]", "save": ("[data-cmd=saveTask]", "#saveT"),
        }, ("title", "dateInput", "tomorrow", "clear", "save"))
        for page in (self.html, self.js):
            self.assertEqual(page("return el('#ed').value"), '2026-12-19')
            self.assertEqual(page("return el('[data-date=tomorrow]').getAttribute('aria-pressed')"), 'true')
        self.html("click('[data-cmd=saveTask]');click('[data-scene=task]')")
        self.js("click('#saveT');detail(items[2])")
        for page in (self.html, self.js):
            self.assertEqual(page("return el('#ed').value"), '2026-12-19')

    def runTest(self):
        self.check_batch()
        self.check_search()
        self.check_queue()
        self.check_task()
        data = {"prototype_sha256": EXPECTED_SHA, "scenes": self.measurements}
        (self.destination / "metrics.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="New directory for captures and metrics")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as private:
        os.environ["LOCALAPPDATA"] = private
        Compare.destination = args.output or Path(private) / "comparison"
        Compare.destination.mkdir(parents=True, exist_ok=False)
        result = unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite([Compare()]))
        return int(not result.wasSuccessful())


if __name__ == "__main__":
    raise SystemExit(main())
