"""Measure switch handlers and frame callbacks without reading the local user profile.

Run python -B -m qa.benchmark_switch from the source root. The window is
transparent, accepts no input, and uses the same built-in project and image
fixtures for every run. Timings are diagnostics, not assertions on host speed.
"""

import base64
from datetime import date
import json
import os
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QImage, QPainter
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import QApplication

from shanji.desktop.window import Desktop
from shanji.diagnostics import configure
from shanji.storage.workspace import Workspace


def seed(store, counts=(8, 120, 500), rest=5, media=True):
    projects = [
        "测试甲 / 门禁",
        "测试乙 / 照明",
        "测试丙 / 控制板",
        "测试甲 / 商务",
        "测试乙 / 商务",
        "试制 / 电源",
    ]
    projects.extend(f"示例项目 {i:02d}" for i in range(7, 51))
    tokens = []
    if media:
        svg = QSvgRenderer("prototype/library/relay-sample.svg")
        assert svg.isValid()
        for i in range(5):
            im = QImage(560 + i * 2, 300, QImage.Format_ARGB32)
            im.fill(0xFFF1F5F8)
            painter = QPainter(im)
            svg.render(painter)
            painter.end()
            buf = QBuffer()
            buf.open(QIODevice.WriteOnly)
            assert im.save(buf, "PNG")
            token = store.start_file("收集测试%d.png" % i)
            store.append(
                token, base64.b64encode(bytes(buf.data())).decode("ascii"), True
            )
            tokens.append(token)
    today = date.today()
    rows = []
    for p, count in enumerate([*counts] + [rest] * (len(projects) - len(counts))):
        name = projects[p].split(" / ")[-1]
        for j in range(count):
            seq = len(rows) + 1
            entry = dict(
                id=seq,
                k="text",
                p=p,
                src=("微信", "邮件", "手动")[j % 3],
                t=name
                + " · "
                + (
                    "样品电源调整为 12V，确认新报价。",
                    "下周三前核对接口位置。",
                    "物料清单已更新，请安排复测。",
                    "客户确认样板颜色，等待报价。",
                )[j % 4]
                + f"  {j + 1:03d}",
                time=f"{10 - (j // 60) % 5:02d}:{59 - j % 60:02d}",
                created=f"{today.year}-{today.month}-{today.day}",
                star=not j % 11,
            )
            if j % 6 == 1:
                entry.update(
                    k="file",
                    t=name + f"报价 V{j + 1}.xlsx",
                    sub="测试附件 · 125 KB",
                    src="文件",
                )
            if j % 6 == 2 and tokens:
                entry.update(
                    k="img",
                    t=name + f"电路图 {j + 1}",
                    attachment=tokens[(j // 6) % len(tokens)],
                    src="截图",
                    sub="模拟截图",
                )
            rows.append(entry)
    store.save(
        json.dumps(
            dict(
                version=1,
                projects=projects,
                pinnedIds=[0, 1, 2],
                usedIds=[0, 1, 2, 3, 4, 5],
                items=rows,
                history=[],
                serial=len(rows) + 1,
                mod="Alt",
                project=0,
                tab=0,
                autoHide=False,
                paper="",
            ),
            ensure_ascii=False,
        )
    )


PROBE = """
const orig=render, stringify=JSON.stringify;
window.lastPerf=null;
window.activePerf=null;
render=(...args)=>{
 const start=performance.now();
 let v=orig(...args);
 if(window.activePerf)activePerf.render+=performance.now()-start;
 return v;
};
JSON.stringify=function(v,...args){
 if(!window.activePerf||v?.version!==1||!v?.projects)return stringify(v,...args);
 const t=performance.now(), result=stringify(v,...args);
 activePerf.snapshot+=performance.now()-t;return result;
};
window.testClick=(selector,name)=>{
 const el=document.querySelector(selector);
 if(!el||!el.getClientRects().length)return false;
 window.lastPerf=null;
 const a=window.activePerf={name,render:0,snapshot:0};
 const t=performance.now();el.click();a.call=performance.now()-t;
 requestAnimationFrame(()=>{a.f1=performance.now()-t;
 requestAnimationFrame(()=>{a.f2=performance.now()-t;
    a.mounted=list.getElementsByTagName('article').length;a.count=(+document.querySelector('.sj-title .sj-total').textContent)||a.mounted;
    a.full=list.querySelectorAll('.sj-record').length;
    a.project=project;a.popup=!popup.hidden; window.activePerf=null;window.lastPerf=a;});
 });
 return true;
};

"""


def evaluate(window, code):
    reply = []
    window.page.runJavaScript("JSON.stringify((()=>{" + code + "})())", 0, reply.append)
    for _ in range(3000):
        QTest.qWait(4)
        if reply:
            return json.loads(reply[0]) if reply[0] else None
    raise RuntimeError("WebEngine did not answer")


def measure(window, selector, name):
    invocation = f"window.testClick({json.dumps(selector)}, {json.dumps(name)})"
    if not evaluate(window, "return " + invocation):
        raise RuntimeError("Control not visible: " + selector)
    for _ in range(950):
        result = evaluate(window, "return window.lastPerf")
        if result:
            QTest.qWait(80)
            return result
        QTest.qWait(10)
    raise RuntimeError("No frame callbacks for " + selector)


def measure_mode(window, library, counts, rounds):
    selector = "#sjSwitch" if library else "#hide"
    evaluate(window, f"document.querySelector('{selector}').click()")
    QTest.qWait(500)
    samples = []
    for iteration in range(rounds + 1):
        for target in (1, 2, 0):
            if library:
                selection = f'#libraryRail .sj-folder[data-project="{target}"]'
                name = f"rail-{target}"
            else:
                opened = measure(window, "#pickP", f"menu-{(target - 1) % 3}")
                assert opened["popup"], opened
                if iteration:
                    samples.append(opened)
                selection = f'#projectChooser button[data-to="{target}"]'
                name = f"chooser-{target}"
            result = measure(window, selection, name)
            assert (
                result["project"] == target
                and result["count"] == counts[target]
                and not result["popup"]
            ), result
            if iteration:
                samples.append(result)
    return samples


def mark_favorites(store):
    """Apply a repeatable distribution to the synthetic 50-project fixture."""
    data = store.data
    data["folderStars"] = [0, 1, 2, 4, 10, 49]
    total = 0
    for index, card in enumerate(data["items"]):
        if card["k"] in ("img", "file"):
            card["star"] = bool((index // 6) % 2)
            total += int(card["star"])
    store.save(json.dumps(data, ensure_ascii=False))
    print("fixtures", len(data["projects"]), len(data["items"]), len(data["folderStars"]), total)


def run(folder, counts, rest, rounds, *, favorites=False, debug=False):
    logs = configure("smoke", debug)
    store = Workspace(folder / "data")
    seed(store, counts, rest)
    if favorites:
        mark_favorites(store)
    window = Desktop(smoke=True, store=store, log_dir=logs)
    try:
        ready = QSignalSpy(window.loaded)
        if not ready.wait(35000):
            raise RuntimeError("No desktop surface")
        QTest.qWait(550)
        evaluate(window, PROBE)
        measurements = []
        for library in (True, False):
            measurements.extend(measure_mode(window, library, counts, rounds))
        for key in dict.fromkeys(row["name"] for row in measurements):
            group = [row for row in measurements if row["name"] == key]
            print(
                key,
                {
                    k: round(median(row[k] for row in group), 1)
                    for k in ("render", "call", "snapshot", "f1", "f2", "count", "full")
                },
            )
        evaluate(
            window,
            "window.savedProbe=null;flushWorkspace().then(ok=>window.savedProbe=ok)",
        )
        for _ in range(100):
            if evaluate(window, "return window.savedProbe"):
                break
            QTest.qWait(15)
        else:
            raise RuntimeError("The test data could not be saved")
        assert (
            store.data["project"] == 0
            and len(store.data["items"]) == sum(counts) + 47 * rest
        )
    finally:
        window.hide()
        store.close()


def main():
    import argparse
    import logging

    parser = argparse.ArgumentParser()
    parser.add_argument("--counts", type=int, nargs=3, default=[8, 120, 500])
    parser.add_argument("--rest", type=int, default=5)
    parser.add_argument("--rounds", type=int, default=5)
    parser.add_argument("--favorites", action="store_true", help="Mark sample folders and files")
    parser.add_argument("--debug", action="store_true", help="Enable detailed local tracing")
    args = parser.parse_args()
    if min(args.counts) < 1 or args.rest < 0 or args.rounds < 1:
        parser.error("Use positive project counts and rounds, and non-negative rest.")
    with TemporaryDirectory(prefix="Shanji-Switch-") as tmp:
        os.environ.update(LOCALAPPDATA=tmp, APPDATA=tmp, TEMP=tmp, TMP=tmp)
        app = QApplication([])
        app.setQuitOnLastWindowClosed(False)
        try:
            run(Path(tmp), args.counts, args.rest, args.rounds,
                favorites=args.favorites, debug=args.debug)
        finally:
            app.processEvents()
            logging.shutdown()


if __name__ == "__main__":
    main()
