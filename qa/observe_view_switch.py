"""Measure Qt surface lag on view switches without capturing the desktop.

Run python -B -m qa.observe_view_switch with a dedicated QA profile. A mismatch
means the Qt widget still returned the old alpha at the sampled position. It
does not prove the Windows compositor presented that frame to the user.
"""

import json
import unittest
from time import perf_counter
from unittest.mock import patch

from PySide6.QtCore import QEventLoop, QPoint, QRect, QSize, Qt, QTimer
from PySide6.QtTest import QTest

from qa.surface import SurfaceHarness


def wait(ms):
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


class ViewSwitch(SurfaceHarness):
    def sample(self, start):
        # Inside the expanded list, or in the collapsed window's right shadow.
        width = self.window.width()
        x = 590 if width >= 680 else width - 6
        image = self.window.grab(QRect(x, 180, 3, 3)).toImage()
        self.assertFalse(image.isNull())
        return {
            "ms": round(1000 * (perf_counter() - start), 1),
            "width": width,
            "alpha": image.pixelColor(1, 1).alpha(),
        }

    def click_center(self, selector):
        xy = self.js(
            """
          const button=el('%s'), r=button.getBoundingClientRect();
          const x=Math.round(r.x+r.width/2),y=Math.round(r.y+r.height/2);
          if(!button.contains(document.elementFromPoint(x,y)))throw Error('covered');
          return [x,y];
        """
            % selector
        )
        view = self.window.view
        target = view.focusProxy()
        pos = target.mapFrom(view, QPoint(*xy))
        self.assertTrue(self.window.rect().contains(target.mapTo(self.window, pos)))
        QTest.mouseClick(target, Qt.LeftButton, Qt.NoModifier, pos)

    def observe(self, expand):
        window = self.window
        applied = []
        original = window.apply_crop
        start = perf_counter()

        def crop(rect, origin):
            before = window.width()
            original(rect, origin)
            if before != window.width() and not applied:
                applied.append(self.sample(start))

        with patch.object(window, "apply_crop", crop):
            self.click_center("#sjSwitch" if expand else "#hide")
            while not applied and perf_counter() - start < 3:
                wait(8)
        self.assertTrue(applied, "No change of window geometry")
        first = applied[0]
        self.assertEqual(first["width"] >= 680, expand)
        # A second sample after the event loop resumes separates a stale crop
        # from a stale surface still seen at the next processing opportunity.
        wait(1)
        resumed = self.sample(start)
        wait(450)
        settled = self.sample(start)
        self.assertEqual(settled["width"], first["width"])
        self.assertEqual(settled["alpha"] > 128, expand)
        return {
            "expand": expand,
            "crop": first,
            "resumed": resumed,
            "settled": settled,
            "different": (first["alpha"] > 128) != expand,
            "after_event": (resumed["alpha"] > 128) != expand,
        }

    def test_observe_native_crop(self):
        self.assertTrue(self.window.smoke)
        self.assertEqual(self.window.windowOpacity(), 0)
        self.window.dock.size = QSize(358, 349)
        self.js("""
          shelf.style.setProperty('--panel-w','358px');
          shelf.style.setProperty('--panel-h','349px');
          for(let i=1;i<=7;i++)add(asText('演练资料'+i),0,true);
          add(asText('演练'.repeat(999)),0,true);render();
        """)
        self.assertTrue(self.flush())
        wait(440)
        result = [self.observe(i % 2 == 0) for i in range(6)]
        summary = {
            "dpi": self.window.devicePixelRatioF(),
            "samples": result,
            "different": sum(d["different"] for d in result),
            "after_event": sum(d["after_event"] for d in result),
        }
        print(json.dumps(summary), flush=True)


if __name__ == "__main__":
    unittest.main()
