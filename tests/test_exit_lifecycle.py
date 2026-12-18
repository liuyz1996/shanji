"""Exercise a single saved exit with two transparent Qt windows in a child process."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from shanji.storage.workspace import Workspace


class ExitLifecycle(unittest.TestCase):
    def test_save_and_quit_with_second_window(self):
        with tempfile.TemporaryDirectory() as folder:
            child = subprocess.run(
                [sys.executable, "-m", "tests.test_exit_lifecycle", folder],
                cwd=Path(__file__).resolve().parents[1],
                env={**os.environ, "LOCALAPPDATA": folder},
                capture_output=True, timeout=30)
            self.assertEqual(child.returncode, 0, (child.stdout, child.stderr))
            store = Workspace(folder)
            try:
                self.assertEqual([item["t"] for item in store.data["items"]], ["exit-test"])
            finally:
                store.close()


def run_child(folder):
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtGui import QCloseEvent
    from PySide6.QtWidgets import QApplication, QWidget
    from shanji.desktop.window import Desktop

    app = QApplication([])
    app.setQuitOnLastWindowClosed(False)
    store = Workspace(folder)
    app.aboutToQuit.connect(store.close)
    window = Desktop(smoke=True, store=store)
    other = QWidget(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus
                    | Qt.WindowTransparentForInput)
    other.setAttribute(Qt.WA_ShowWithoutActivating)
    other.setWindowOpacity(0)
    other.show()

    def exercise():
        # An ordinary close still hides the panel and keeps Qt alive.
        if window.close() or window.isVisible() or not window.closed_to_tray:
            app.exit(7)
            return
        window.wake()
        window.show()
        if not window.isVisible() or not other.isVisible():
            app.exit(6)
            return
        window.js("""
            q.value = 'exit-test';
            document.querySelector('#pin').click();
            document.querySelector('#quitApp').click();
            document.querySelector('#saveAndQuit').click();
        """)

    window.loaded.connect(exercise)
    QTimer.singleShot(15000, lambda: app.exit(9))
    code = app.exec()
    if code:
        return code
    # Qt may close the other window first. Check the final close policy even
    # on platforms where quit() did not dispatch a Close to the panel itself.
    event = QCloseEvent()
    event.ignore()
    app.sendEvent(window, event)
    return 0 if event.isAccepted() else 8


if __name__ == "__main__":
    sys.exit(run_child(sys.argv[1]))
