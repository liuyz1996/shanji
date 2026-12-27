"""Run end-to-end Qt switch samples in a clean generated workspace.

Frame callbacks sample browser progress. Check the destination, intermediate
positions and settled state independently of physical display refresh.
"""

import json
import logging
import os
import sys
from itertools import pairwise
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import QApplication

from qa.benchmark_switch import Desktop, Workspace, configure, evaluate, seed


OBSERVE = """
window.measureChange=(selector,group,name)=>{
    const target=document.querySelector(selector);
    const host=document.querySelector(group);
    const result={name,first:null,progress:[],ms:[],selected:false};
    window.lastChange=null;
    if(!target || !host)throw Error('Missing target');
    const started=performance.now();
    target.click();
    const read=now=>{
      const age=Math.round(performance.now()-started);
      const layer=host.querySelector('.sj-flight,.sj-plate');
      const player=layer?.getAnimations()[0];
      if(player && host.dataset.sjGlide) {
        if(result.first==null)result.first=age;
        result.ms.push(age);
        result.progress.push(Math.round(player.effect.getComputedTiming().progress*1000));
      }
      if(age<800 && (player || result.first==null))requestAnimationFrame(read);
      else{
        const button=document.querySelector(selector);
        result.selected=button?.getAttribute('aria-pressed')==='true';
        result.landed=!host.dataset.sjGlide;
        window.lastChange=result;
      }
    };
    requestAnimationFrame(read);
};
return matchMedia('(prefers-reduced-motion: reduce)').matches;
"""


def observe(window, selector, group, label):
    args = json.dumps([selector, group, label])
    evaluate(window, "measureChange(..." + args + ")")
    for _ in range(160):
        QTest.qWait(24)
        sample = evaluate(window, "return window.lastChange")
        if not sample:
            continue
        values = sample["progress"]
        assert (
            sample["selected"]
            and sample["landed"]
            and any(0 < v < 1000 for v in values)
        ), sample
        sample.update(
            count=len(values),
            biggest=max((abs(a - b) for a, b in pairwise(values)), default=0),
            mid=len(set(p for p in values if 0 < p < 995)),
        )
        return sample
    raise RuntimeError(label)


def run(root):
    original_hook = sys.excepthook
    log = configure("smoke", False)
    # Leave benchmark assertions on stderr after its temporary log is gone.
    sys.excepthook = original_hook
    store = Workspace(root / "samples")
    seed(store)
    window = Desktop(smoke=True, store=store, log_dir=log)
    try:
        ready = QSignalSpy(window.loaded)
        if not ready.wait(20000):
            raise RuntimeError("window did not load")
        QTest.qWait(380)
        if evaluate(window, OBSERVE):
            raise RuntimeError("Reduced motion enabled")
        results = []
        for name, group, key in (
            ("tab", "nav", "tab"),
            ("project", ".sj-projects", "project"),
            ("purpose", ".sj-purpose", "purpose"),
        ):
            if name == "project":
                evaluate(window, "document.querySelector('#sjSwitch').click()")
            if name == "purpose":
                evaluate(window, "sjDesktop.importText('仅用于隔离测量')")
            QTest.qWait(490)
            for i in range(3):
                for n in (1, 2, 0):
                    hit = group + " button[data-" + key + '="' + str(n) + '"]'
                    sample = observe(window, hit, group, name)
                    if i:
                        results.append(sample)
            rows = [r for r in results if r["name"] == name]
            print(
                name,
                {
                    k: median(r[k] for r in rows)
                    for k in ("first", "count", "biggest", "mid")
                },
                "largest step",
                max(r["biggest"] for r in rows),
                flush=True,
            )
        evaluate(window, "sjDesktop.dismissPicker()")
    finally:
        window.hide()
        store.close()
        logging.shutdown()


if __name__ == "__main__":
    with TemporaryDirectory(prefix="Shanji-Motion-") as path:
        os.environ.update(LOCALAPPDATA=path, APPDATA=path, TEMP=path, TMP=path)
        app = QApplication([])
        app.setQuitOnLastWindowClosed(False)
        run(Path(path))
