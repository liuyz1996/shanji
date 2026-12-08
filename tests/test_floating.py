"""Desktop geometry, launch log isolation and shortcut restore regressions."""
import logging
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from PySide6.QtCore import QRect, QPoint, QSize
from shanji.desktop.docking import nearest, place


class FloatingTests(unittest.TestCase):
    def test_snap_on_negative_monitor(self):
        area = QRect(-1920, 0, 1920, 1040)
        for name, x, y in [('left', -1912, 80), ('right', -360, 80),
                           ('top', -1100, 10), ('bottom', -1100, 470)]:
            rect = QRect(x, y, 356, 572)
            self.assertEqual(nearest(rect, area), name)
            self.assertEqual(getattr(place(rect, area, name), name)(), getattr(area, name)())
        self.assertEqual(nearest(QRect(-1100, 120, 356, 572), area), '')

    def test_separate_logs(self):
        with tempfile.TemporaryDirectory() as root:
            code = """from shanji.diagnostics import configure, LOG
for n in range(2):
    configure('desktop')
    LOG.info('session=%d',n)
"""
            subprocess.run([sys.executable, '-c', code], check=True,
                           env={**os.environ, 'LOCALAPPDATA':root})
            files = sorted((Path(root)/'Shanji/logs').glob('shanji_*.log'))
            self.assertEqual(len(files), 2)
            for n, path in enumerate(files):
                self.assertRegex(path.name, r"shanji_\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2}_")
                self.assertTrue(path.read_text().strip().endswith(f'session={n}'))

    def test_window_lifecycle(self):
        result = subprocess.run([sys.executable, '-m', 'tests.floating_case'],
                                timeout=35, capture_output=True)
        self.assertEqual(result.returncode, 0, (result.stdout, result.stderr))
