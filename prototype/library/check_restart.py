"""Save, reopen and remove annotations across three independent Qt processes.

Each process gets the same throwaway disk profile, never the user's browser profile.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from check import HERE, QApplication, QTest, Stage
from check_review import Feedback
from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWebEngineCore import QWebEngineProfile


def phase(root, html, selector, operation):
    def isolated_profile(parent):
        profile = QWebEngineProfile("ReviewTest", parent)
        profile.setPersistentStoragePath(str(root / "profile"))
        profile.setCachePath(str(root / "cache"))
        profile.setHttpCacheType(QWebEngineProfile.MemoryHttpCache)
        if profile.isOffTheRecord():
            raise AssertionError("Disk-backed test profile unavailable")
        return profile

    app = QApplication([])
    with patch("render.QWebEngineProfile", isolated_profile):
        stage = Stage(html, 1340, 848, offscreen=True)
    try:
        probe = Feedback(stage, root)
        no_badge = "one('#annotate [data-count]').hidden"
        if operation == "write":
            probe.check("empty before writing", no_badge)
            probe.click("#annotate")
            probe.mark(selector, "重启后核对这条意见")
            probe.check("saved locally", """
                shown('.sjr-storage') && text(one('.sjr-storage')).includes('已保存')
            """)
        elif operation == "reopen":
            probe.check("restored badge", "Number(one('#annotate [data-count]').textContent)===1")
            probe.click("#annotate [data-count]")
            probe.check("one original opinion", """
                nodes('.sjr-item').length===1 && one('.sjr-opinion').textContent==='重启后核对这条意见'
            """)
            probe.click(".sjr-item button")
            probe.click(".sjr-remove")
            probe.click(".sjr-remove")
            probe.check("removed from the current session", no_badge)
        else:
            probe.check("removed note stays removed after restart", no_badge)
        # Give the Chromium storage backend a chance to flush before shutting down.
        QTest.qWait(1400)
        stage.assert_clean()
        print("PASS", selector, operation, flush=True)
    finally:
        stage.close()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        app.processEvents()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library", type=Path, default=HERE / "index.html")
    parser.add_argument("--workbench", type=Path, default=HERE.parent / "workbench" / "index.html")
    parser.add_argument("--worker", nargs=3, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        html, selector, operation = args.worker
        phase(Path(os.environ["SHANJI_REVIEW_TEST_ROOT"]), Path(html), selector, operation)
        return
    with TemporaryDirectory(prefix="Shanji-Review-Restart-") as root:
        env = dict(os.environ, LOCALAPPDATA=root, APPDATA=root, TEMP=root, TMP=root,
                   SHANJI_REVIEW_TEST_ROOT=root)
        for html, selector in [(args.library, ".searchBox"), (args.workbench, "#searchbox")]:
            for operation in ("write", "reopen", "verify"):
                subprocess.run([sys.executable, "-B", __file__, "--worker",
                                str(html.resolve(strict=True)), selector, operation],
                               env=env, check=True, timeout=100)
    print("Both prototypes passed the restart check", flush=True)


if __name__ == "__main__":
    main()
