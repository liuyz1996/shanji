"""Rehearse one of the five release workloads on generated records only.

Run from the source root with a new results directory. Each invocation uses
a fresh process and a private profile. The QTest clock matches the old audit.
Use --clock event for a nested Qt event loop during asynchronous checks.
"""

import argparse
import json
import logging
import os
import time
from datetime import date
from math import ceil
from pathlib import Path
from statistics import median

from PySide6.QtCore import QEventLoop, Qt, QTimer
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import QApplication

from shanji import __version__
from shanji.desktop.window import Desktop
from shanji.diagnostics import configure
from shanji.storage.workspace import Workspace

LEVELS = {100: 10, 1000: 50, 10000: 100, 50000: 500, 100000: 1000}
METRICS = ("sync", "frame1", "frame2", "totalRoundtrip", "flushed")
TOPICS = (
    "12V 供电改版",
    "确认交期",
    "客户反馈",
    "更新原理图",
    "例会纪要",
    "客户询价",
    "核对价格",
    "调整信号",
)
JS_PROBE = r"""
window.qaBench=(kind,arg)=>{
  const el=s=>document.querySelector(s),click=s=>{const b=el(s);if(!b||!b.getClientRects().length)throw Error(s);b.click()};
  window.qaResult=null;
  const start=performance.now();
  if(kind==='switch'){
    click('#libraryRail .sj-folder[data-project="'+arg+'"]');
    if(project!==arg || !popup.hidden) throw Error('unexpected target '+project);
  } else if(kind==='quick'){
    sjDesktop.importText('请按 12V 方案重新报价');
    if(drop.hidden || !el('#drop .frow'))throw Error('quick not open');
  } else if(kind==='search'){
    search.value=arg;search.dispatchEvent(new Event('input',{bubbles:true}));
  } else if(kind==='global'){
    search.value=arg; search.dispatchEvent(new Event('input',{bubbles:true}));
  } else if(kind==='star') {
    click('#list article[data-id="1"] [data-act=star]');
  }
  const call=performance.now()-start;
  requestAnimationFrame(()=>{
    const f1=performance.now()-start;
    requestAnimationFrame(()=>{
      const f2=performance.now()-start;
      qaResult={sync:call,frame1:f1,frame2:f2,id:project,records:items.length,shown:document.querySelectorAll('#list .sj-record').length,total:document.querySelector('.sj-title .sj-total')?.textContent};
    });
  });
};
"""


def sample(index, total):
    slot = index % 20
    day = date.today()
    if slot < 7:
        project = 0 if slot < 5 else 1
    else:
        project = 2 + (index // 20 * 13 + slot - 7) % (total - 2)
    kind = (index // 20 + slot) % 8
    label = f"{TOPICS[kind]} · SJ{index + 1:06}"
    item = {
        "k": "text",
        "src": ("消息", "邮件", "手动")[index % 3],
        "t": label,
        "id": index + 1,
        "p": project,
        "time": f"11:{index % 60:02}",
        "created": f"{day.year}-{day.month}-{day.day}",
        "star": not index % 13,
    }
    if kind in (3, 6):
        item.update(
            k="file",
            src="文件",
            t=label + (".xlsx" if kind == 6 else ".pdf"),
            sub="类型样例 · 120 KB",
        )
    return item


def prepare(path, count):
    total = LEVELS[count]
    store = Workspace(path)
    try:
        body = {
            "version": 1,
            "projects": [f"模拟客户{i:04} / 项目{i:04}" for i in range(total)],
            "items": [sample(i, total) for i in range(count)],
            "history": [],
            "serial": count + 1,
            "project": 0,
            "tab": 0,
            "mod": "Alt",
            "pinnedIds": [0, 1, 2],
            "usedIds": [0, 1, 2, 3, 4, 5],
            "folderStars": [0, 1, 2],
        }
        store.save(json.dumps(body, ensure_ascii=False, separators=(",", ":")))
    finally:
        store.close()


def wait_events(ms):
    loop = QEventLoop()
    timer = QTimer()
    timer.setSingleShot(True)
    timer.setTimerType(Qt.PreciseTimer)
    timer.timeout.connect(loop.quit)
    timer.start(ms)
    loop.exec()


def metrics(values):
    ordered = sorted(values)
    return {
        "n": len(ordered),
        "p50": round(median(ordered), 3),
        "p95": round(ordered[ceil(len(ordered) * 0.95) - 1], 3),
        "p99": round(ordered[ceil(len(ordered) * 0.99) - 1], 3),
    }


class Probe:
    def __init__(self, store, folder, clock):
        self.store = store
        self.wait = wait_events if clock == "event" else QTest.qWait
        self.window = Desktop(smoke=True, store=store, log_dir=folder)
        if not QSignalSpy(self.window.loaded).wait(95000):
            raise TimeoutError("Test window failed to initialize")
        self.wait(370)
        self.js(JS_PROBE)
        self.flush()
        self.samples = {}

    def js(self, code):
        result = []
        script = (
            "(()=>{try{return JSON.stringify({val:(()=>{"
            + code
            + "})()})}catch(e){return JSON.stringify({err:String(e)})}})()"
        )
        self.window.page.runJavaScript(script, 0, result.append)
        limit = time.monotonic() + 50
        while not result and time.monotonic() < limit:
            self.wait(5)
        if not result or not result[0]:
            raise TimeoutError("No JavaScript response")
        reply = json.loads(result[0])
        if "err" in reply:
            raise RuntimeError(reply["err"])
        return reply.get("val")

    def until(self, expression):
        limit = time.monotonic() + 50
        while time.monotonic() < limit:
            value = self.js("return " + expression)
            if value is not None and value is not False:
                return value
            self.wait(7)
        raise TimeoutError("Expected condition was not reached")

    def flush(self):
        self.js(
            "window.qaFlushed=null;flushWorkspace().then(v=>window.qaFlushed={ok:v})"
        )
        if not self.until("window.qaFlushed")["ok"]:
            raise RuntimeError("Workspace save was rejected")

    def one(self, kind, arg):
        start = time.perf_counter()
        self.js(f"qaBench({json.dumps(kind)},{json.dumps(arg)});")
        record = self.until("qaResult")
        record["totalRoundtrip"] = 1000 * (time.perf_counter() - start)
        if record["records"] != len(self.store.data["items"]):
            raise AssertionError("Record count changed")
        if kind == "quick":
            self.js("document.querySelector('#drop .cancel').click()")
            self.until("drop.hidden && !quickActive")
        if kind in ("quick", "switch", "star"):
            self.flush()
        record.update(arg=arg, flushed=1000 * (time.perf_counter() - start))
        return record

    def batch(self, name, cycle, rounds, pause):
        samples = []
        for i in range(rounds + len(cycle)):
            record = self.one(name, cycle[i % len(cycle)])
            if i >= len(cycle):
                samples.append(record)
            self.wait(pause)
        self.samples[name] = samples

    def exercise(self, focused):
        self.batch("quick", [0], 2 if focused else 100, 60)
        self.js("document.querySelector('#sjSwitch').click()")
        self.until(
            "document.body.classList.contains('library-mode') && shelf.offsetWidth>=600"
        )
        self.wait(480)
        self.batch("switch", [1, 0], 4 if focused else 100, 60)
        self.js(
            "selectP(-1);go(0);if(document.querySelector('#search').hidden)document.querySelector('#find').click()"
        )
        self.flush()
        self.wait(400)
        self.batch(
            "search",
            ["SJ000001", "SJ000002", "SJ000003", "无此词"],
            4 if focused else 100,
            25,
        )
        self.batch("global", ["12v", "核对价格"], 2 if focused else 20, 40)
        self.js("selectP(0);go(0)")
        self.wait(490)
        self.batch("star", [True, False], 20 if focused else 10, 80)
        self.flush()
        return {
            name: {field: metrics(row[field] for row in rows) for field in METRICS}
            for name, rows in self.samples.items()
        }


def run(folder, count, clock, focused):
    folder = folder.absolute()
    folder.mkdir(exist_ok=False, parents=True)
    for name in ("TEMP", "TMP", "APPDATA", "LOCALAPPDATA", "SHANJI_QA_HOME"):
        os.environ[name] = str(folder)
    os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = (
        "--disable-background-networking --disable-sync"
    )
    target = folder / "db"
    prepare(target, count)
    app = QApplication([])
    app.setQuitOnLastWindowClosed(False)
    logs = configure("scale", True)
    store = Workspace(target)
    try:
        probe = Probe(store, logs, clock)
        result = probe.exercise(focused)
        probe.window.hide()
    finally:
        store.close()
        logging.shutdown()
    other = Workspace(target)
    try:
        if (
            len(other.data["items"]) != count
            or not other.data["items"][0].get("star")
            or other.db.execute("PRAGMA integrity_check").fetchone() != ("ok",)
        ):
            raise AssertionError("Reopen or integrity check failed")
    finally:
        other.close()
    output = {
        "version": __version__,
        "n": count,
        "projects": LEVELS[count],
        "clock": clock,
        "focused": focused,
        "agg": result,
        "samples": probe.samples,
        "ok": True,
    }
    (folder / "measurement.json").write_text(
        json.dumps(output, indent=2), encoding="utf-8"
    )
    print(
        "switch",
        result["switch"]["frame2"],
        "star",
        result["star"]["frame2"],
        "star including acknowledgement",
        result["star"]["flushed"],
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New results directory")
    parser.add_argument("--count", type=int, choices=LEVELS, default=1000)
    parser.add_argument("--clock", choices=["qtest", "event"], default="qtest")
    parser.add_argument(
        "--focus-star",
        action="store_true",
        help="Short warmup, then 20 favorite changes",
    )
    args = parser.parse_args()
    run(args.output, args.count, args.clock, args.focus_star)
