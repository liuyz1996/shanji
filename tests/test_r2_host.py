"""Host regressions with synthetic inputs and no system hook or clipboard."""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from PySide6.QtCore import QLockFile, QPoint, QRect, QSettings, QSize
from PySide6.QtWidgets import QApplication

from shanji.app import Controller, _forward_command, _listen_for_commands
from shanji.desktop.docking import Dock
from shanji.desktop.layouts import default_size, home_position


class Host(unittest.TestCase):
    def test_fields_independently_validated(self):
        area = QRect(0, 0, 1440, 900)
        home = home_position(area, default_size("floating", "comfort"), "floating")
        for size, pos, expected_size, expected_pos in [
                ("bad", "@Point(11 15)", QSize(), QPoint(11, 15)),
                ("410,548", "oops", QSize(), home),
                ("@Size(500 520)", "bad", QSize(500, 520), home),
                ("@Size(50000 22222)", "@Point(2000000000 0)", QSize(), home)]:
            with self.subTest(size=size), TemporaryDirectory() as folder:
                path = Path(folder, "window.ini")
                path.write_text(f"[General]\nsize={size}\nposition={pos}\nside=right\n")
                dock = Dock.__new__(Dock)
                dock.settings = QSettings(str(path), QSettings.IniFormat)
                dock._layouts = {}
                dock.mode = "floating"
                dock.reading = "comfort"
                dock._load_position(area)
                self.assertEqual((dock.size, dock.pos, dock.side), (expected_size, expected_pos, "right"))

    def test_settings_failure_and_retry(self):
        with TemporaryDirectory() as folder:
            path = Path(folder, "window.ini")
            path.mkdir()
            dock = Dock.__new__(Dock)
            dock.__dict__.update(window=Mock(), settings=QSettings(str(path), QSettings.IniFormat),
                                 mode="floating", _layouts={}, pos=QPoint(), size=QSize(), side="",
                                 pinned=True, reading="comfort", previews=True, preview_delay=210,
                                 preview_follow=True, transparency=4)
            with self.assertLogs("shanji", "WARNING"):
                dock.save()
            self.assertIn("本次", dock.window.js.call_args.args[0])
            self.assertTrue(dock.pinned)
            path.rmdir()
            dock.save()
            self.assertTrue(path.is_file())
            self.assertEqual(dock.settings.status(), QSettings.NoError)
            self.assertIn("pinned=true", path.read_text())

    def test_pause_resume(self):
        c = Mock()
        w = c.parent()
        w.exit_started = None
        w.renderer_failed = False
        c._settings = c._dismissing = w.importing = False
        c.hook.probe = c.capture.active = None
        for enabled in (False, True):
            Controller.toggle(c, enabled)
            if not enabled:
                Controller.collect_clipboard(c)
                c._read_clip.assert_not_called()
            c.tray.paste.setEnabled.assert_called_with(enabled)
            w.js.assert_called_with(f"sjDesktop.setCollectionEnabled({str(enabled).lower()})")

    def test_startup_command_ack_and_coalescing(self):
        window = Mock()
        window.controller.started = window.renderer_failed = window.exit_approved = False
        window.exit_started = None
        with patch("shanji.app.QLocalServer") as factory:
            server = _listen_for_commands(Mock(), window, "fixture")
            wake = server.newConnection.connect.call_args.args[0]
            for cmd, result in [(b"show", b"queued"), (b"restart", b"queued"),
                                (b"restart", b"queued"), (b"quit", b"busy")]:
                server.hasPendingConnections.side_effect = [True, False]
                client = server.nextPendingConnection.return_value = Mock()
                client.readLine.return_value = cmd + b"\n"
                wake()
                client.write.assert_called_once_with(result + b"\n")
            window.request_restart.assert_not_called()
            window.controller.started = True
            ready = window.loaded.connect.call_args.args[0]
            ready()
            ready()
            window.request_restart.assert_called_once()
            window.request_exit.assert_not_called()
            window.reopen.assert_not_called()
            factory.assert_called_once()

    def test_sender_requires_ack(self):
        with patch("shanji.app.QLocalSocket") as factory:
            client = factory.return_value
            client.write.return_value = 8
            for reply, expected in [(b"busy\n", 1), (b"", 1), (b"queued\n", 0), (b"accepted\n", 0)]:
                client.readLine.return_value = reply
                self.assertEqual(_forward_command("fixture", b"restart", QLockFile.LockFailedError), expected)

    def test_renderer_failure(self):
        with TemporaryDirectory() as folder:
            result = subprocess.run([sys.executable, "-B", "-m", "tests.test_r2_host", folder],
                                    env={**os.environ, "QT_QPA_PLATFORM": "offscreen", "LOCALAPPDATA": folder},
                                    capture_output=True, timeout=40)
            self.assertEqual(result.returncode, 0, result.stderr)


def simulate(folder):
    from PySide6.QtCore import QTimer
    from shanji.desktop.window import Desktop
    from shanji.storage.workspace import Workspace

    app = QApplication([])
    app.setQuitOnLastWindowClosed(False)
    store = Workspace(folder)
    window = Desktop(smoke=True, store=store)
    window.dock.poll.stop()
    status = window.page.RenderProcessTerminationStatus.CrashedTerminationStatus
    window.request_restart()
    request = window.exit_sequence
    with patch("shanji.desktop.window.QMessageBox") as dialog, patch.object(QApplication, "quit") as quit_app:
        window.smoke = False
        window.render_terminated(status, 1)
        window.render_terminated(status, 1)
        assert not window.exit_guard.isActive() and not window.active_exit(request)
        assert not window.restart_requested
        dialog.return_value.open.assert_called_once()
        window.bridge.flushed(request, True)
        quit_app.assert_not_called()
        QTimer.singleShot(0, app.quit)
        window.exit_approved = True
        app.exec()
    store.close()


if __name__ == "__main__":
    simulate(sys.argv[1])
