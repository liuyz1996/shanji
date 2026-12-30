"""Compare project switches, search, stars and hundred-file receipts.

Only newly generated data and a transparent Qt fixture are used. The first
N references model previously committed links, not files on the host. Newly
imported files are created in the chosen new output directory and checked
again after opening the workspace. Times include JS round trips to the probe.
"""

import argparse
import json
import logging
import os
import statistics
import time
from datetime import date
from math import ceil
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from qa.benchmark_library import Probe, wait_events
from shanji.diagnostics import configure
from shanji.storage.references import LocalFile
from shanji.storage.workspace import Workspace


def seed(w, root, n):
    now = date.today()
    d = f"{now.year}-{now.month}-{now.day}"
    rows = []
    hist = []
    entries = []
    for i in range(n):
        p = i % 2
        rank = i // 2 + 1
        title = (
            ("B" if p == 0 else "C")
            + (f"-M{rank:02}" if rank <= 80 else f"-标准测试资料-{rank:06}")
            + ".txt"
        )
        token = f"{i + 1:032x}"
        entries.append((token, str(root / "old" / title), str(i)))
        row = dict(
            id=i + 1,
            t=title,
            k="file",
            p=p,
            src="文件",
            time="09:15",
            created=d,
            pin=False,
            done=False,
            canCopy=True,
            sourceRef=token,
            explicit=True,
            sub="关联原件 · 1 KB",
        )
        rows.append(row)
        hist.append(
            dict(
                t=title,
                src="收下资料 · 模拟客户" + str(p),
                p=p,
                time="2026/12/30 09:15",
                origin="文件",
                value=row,
            )
        )
    data = dict(
        version=1,
        items=rows,
        history=hist,
        projects=["宏达科技 / 商务", "恒大电子 / 门锁主板"]
        + ["演练" + str(k) for k in range(48)],
        tab=0,
        project=0,
        serial=n + 1,
        pinnedIds=[0, 1, 2],
        usedIds=[0, 1],
        mod="Alt",
        collectionKey="Alt",
        captureMode="double",
        autoHide=False,
        paper="",
        folderRefs={},
        folderStars=[],
    )
    with w.db:
        w.db.executemany("INSERT INTO file_links VALUES(?,?,?)", entries)
    body = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    w.save(body)
    print("seed", n, len(body), flush=True)


def measure(root, n, rounds, batches):
    root = root.absolute()
    root.mkdir(parents=True, exist_ok=False)
    for key in ("TEMP", "TMP", "LOCALAPPDATA", "APPDATA", "SHANJI_QA_HOME"):
        os.environ[key] = str(root)
    os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = (
        "--disable-background-networking --disable-sync"
    )
    app = QApplication([])
    app.setQuitOnLastWindowClosed(False)
    database = Workspace(root / "sample")
    try:
        seed(database, root, n)
    finally:
        database.close()
    start = time.perf_counter()
    w = Workspace(root / "sample")
    probe = Probe(w, configure("bench", True), "event")
    j = probe.js
    flush = probe.flush
    deltas = []
    last = time.perf_counter()

    def tick():
        nonlocal last
        t = time.perf_counter()
        deltas.append((t - last) * 1000)
        last = t

    timer = QTimer()
    timer.setInterval(20)
    timer.timeout.connect(tick)
    timer.start()

    def summary(vals):
        seq = sorted(vals)
        return {
            "count": len(seq),
            "p50": round(statistics.median(seq), 2),
            "p95": round(seq[ceil(len(seq) * 0.95) - 1], 2),
            "max": round(max(seq), 2),
        }

    def js(s):
        return j(
            "const find=s=>document.querySelector(s),click=s=>{const b=find(s);if(!b)throw Error(s);b.click()};"
            + s
        )

    def done():
        return round(1000 * (time.perf_counter() - t0), 2)

    out = dict(n=n, loadedSec=time.perf_counter() - start, stars=[], batches=[])
    print("loaded", out["loadedSec"], flush=True)

    def record():
        (root / "times.json").write_text(json.dumps(out, indent=2))

    try:
        js("click('#sjSwitch')")
        probe.until("document.body.classList.contains('library-mode')")
        wait_events(490)
        for i in range(rounds):
            p = (i + 1) % 2
            search = ("B" if not p else "C") + f"-M{i // 2 + 1:02}"
            t0 = time.perf_counter()
            js(
                f"""click('#libraryRail .sj-folder[data-project="{p}"]');if(tab!==0)go(0);if (document.querySelector('#search').hidden)click('#find')"""
            )
            deltas.clear()
            wait_events(140)
            js(
                "search.value="
                + json.dumps(search[0])
                + ";search.dispatchEvent(new Event('input',{bubbles:true}))"
            )
            echo = done()
            js(
                "search.value="
                + json.dumps(search)
                + ";search.dispatchEvent(new Event('input',{bubbles:true}))"
            )
            wait_events(60)
            assert js("return list.querySelectorAll('article[data-id]').length") == 1
            t0 = time.perf_counter()
            js("""click('#list article[data-id] [data-act=star]')""")
            trigger = done()
            probe.until(
                "document.querySelector('#starReceipt') ? "
                "!!document.querySelector('#starReceipt:not([hidden]) [data-act=undo-favorite]') : "
                "!document.querySelector('#toast').hidden && document.querySelector('#toast').innerText.includes('撤销')"
            )
            ack = done()
            flush()
            state = js("return [project,tab,search.value]")
            info = dict(
                echo=echo,
                trigger=trigger,
                ack=ack,
                stable=(state == [p, 0, search]),
                maxgap=round(max(deltas or [0]), 2),
            )
            out["stars"].append(info)
            record()
            print("star", i, info, flush=True)
            if state[1] != 0:
                js("go(0)")
            if state[2]:
                js("search.value='';search.dispatchEvent(new Event('input'))")
            wait_events(130)
        for b in range(batches):
            offers = []
            for k in range(100):
                path = root / f"演练新增-{b}-{k}.txt"
                path.write_bytes(b"SJ test")
                offers.append(w.references.offer(LocalFile.inspect(path)))
            js("sjDesktop.importFiles({files:" + json.dumps(offers) + "})")
            probe.until("!!document.querySelector('#switchFolders')")
            js("click('#switchFolders')")
            wait_events(200)
            t0 = time.perf_counter()
            deltas.clear()
            js("""click('#drop [data-to="1"]')""")
            trigger = done()
            probe.until(
                "!document.querySelector('#toast').hidden&&document.querySelector('#toast').innerText.includes('撤销')"
            )
            ack = done()
            flush()
            info = dict(trigger=trigger, ack=ack, maxgap=round(max(deltas or [0]), 2))
            print("batch", b, info, flush=True)
            out["batches"].append(info)
            record()
            wait_events(160)
        for tag in ("stars", "batches"):
            if out[tag]:
                out[tag + "Stats"] = {
                    k: summary([a[k] for a in out[tag]])
                    for k in out[tag][0]
                    if k != "stable"
                }
        print("timing", out["starsStats"], out.get("batchesStats"), flush=True)
        timer.stop()
        probe.window.hide()
        probe.window.storage.writer.drain()
        w.close()
        w = Workspace(root / "sample")
        assert len(w.data["items"]) == n + 100 * batches
        assert sum(bool(t.get("star")) for t in w.data["items"]) == rounds
        assert len(w.data["history"]) == n + rounds + 100 * batches
        for target in (0, 1):
            selected = {
                r["t"] for r in w.data["items"] if r.get("star") and r["p"] == target
            }
            assert selected == {
                ("C" if target else "B") + f"-M{i:02}.txt"
                for i in range(1, rounds // 2 + 1)
            }
        assert len(set(v["sourceRef"] for v in w.data["items"])) == len(w.data["items"])
        for row in w.data["items"][: 100 * batches]:
            assert row["p"] == 1 and not row.get("attachment")
            assert (root / row["t"]).read_bytes() == b"SJ test"
        assert w.db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert w.db.execute("SELECT COUNT(*) FROM file_links").fetchone() == (
            n + 100 * batches,
        )
        out["ok"] = True
        record()
        print("checked", len(w.data["items"]), flush=True)
    finally:
        timer.stop()
        probe.window.hide()
        probe.window.storage.writer.drain()
        w.close()
        logging.shutdown()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="New output directory")
    parser.add_argument(
        "--count", type=int, choices=(1000, 10000, 100000), default=1000
    )
    parser.add_argument("--rounds", type=int, choices=range(2, 61, 2), default=30)
    parser.add_argument("--batches", type=int, choices=range(6), default=3)
    args = parser.parse_args()
    measure(args.folder, args.count, args.rounds, args.batches)
