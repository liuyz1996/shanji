"""Host regressions with synthetic inputs and no system hook or clipboard."""
import json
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
            for cmd, result in [(b"quit", b"accepted"), (b"unknown", b"invalid")]:
                server.hasPendingConnections.side_effect = [True, False]
                client = server.nextPendingConnection.return_value = Mock()
                client.readLine.return_value = cmd + b"\n"
                wake()
                client.write.assert_called_once_with(result + b"\n")
            window.request_exit.assert_called_once()
            factory.assert_called_once()

    def test_sender_requires_ack(self):
        with patch("shanji.app.QLocalSocket") as factory:
            client = factory.return_value
            client.write.return_value = 8
            for reply, expected in [(b"busy\n", 1), (b"", 1), (b"queued\n", 0), (b"accepted\n", 0)]:
                client.readLine.return_value = reply
                self.assertEqual(_forward_command("fixture", b"restart", QLockFile.LockFailedError), expected)

    def test_renderer_failure(self):
        from shanji.storage.workspace import Workspace

        for stage in ("startup", "editing", "saving"):
            with self.subTest(stage=stage), TemporaryDirectory() as folder:
                result = subprocess.run([sys.executable, "-B", "-m", "tests.test_r2_host", folder, stage],
                                        env={**os.environ, "QT_QPA_PLATFORM": "offscreen", "LOCALAPPDATA": folder},
                                        capture_output=True, timeout=40)
                self.assertEqual(result.returncode, 0, result.stderr)
                store = Workspace(folder)
                try:
                    self.assertEqual([item["t"] for item in store.data["items"]], ["committed"])
                finally:
                    store.close()


def simulate(folder, stage):
    from PySide6.QtCore import QTimer
    from PySide6.QtTest import QSignalSpy
    from shanji.desktop.window import Desktop
    from shanji.storage.workspace import Workspace

    app = QApplication([])
    assert app.platformName() == "offscreen"
    app.setQuitOnLastWindowClosed(False)
    store = Workspace(folder)
    store.save(json.dumps(dict(version=1, projects=["sample"], items=[dict(id=1, t="committed", p=0, k="text")],
                               history=[], pinnedIds=[], usedIds=[], project=0, tab=0, serial=2, mod="Alt")))
    app.aboutToQuit.connect(store.close)
    Path(folder, "window.ini").write_text("[General]\nsize=410,548\nposition=bad\nreading=large\n")
    window = Desktop(smoke=True, store=store)
    window.dock.poll.stop()
    status = window.page.RenderProcessTerminationStatus.CrashedTerminationStatus
    loaded = QSignalSpy(window.loaded)
    if stage != "startup":
        assert loaded.wait(15000)
        assert window.dock.reading == "large" and window.dock.size == QSize()
        window.js("q.value='draft'")
    if stage == "saving":
        window.request_restart()
        assert window.exit_guard.isActive()
    request = window.exit_sequence
    paused = QSignalSpy(window.exit_pending)
    # Render termination is injected, never terminate a real renderer. Only the
    # isolated offscreen child may exercise the actual native message box.
    window.smoke = False
    window.page.renderProcessTerminated.emit(status, 1)
    window.page.renderProcessTerminated.emit(status, 1)
    assert window.renderer_failed and not window.exit_approved
    assert paused.count() == 1 and paused.at(0) == [True]
    assert not window.exit_guard.isActive() and not window.active_exit(request)
    assert not window.restart_requested
    dialog = window.recovery_dialog
    assert dialog.isVisible() and "草稿" in dialog.text()
    window.bridge.flushed(request, True)
    window.request_restart()
    window.request_exit()
    assert not window.restart_requested and not window.exit_approved
    assert not window.exit_guard.isActive() and window.recovery_dialog is dialog
    restart = stage == "editing"
    label = "重新启动闪记" if restart else "退出闪记"
    button = next(button for button in dialog.buttons() if button.text() == label)
    QTimer.singleShot(0, button.click)
    QTimer.singleShot(5000, lambda: app.exit(9))
    assert app.exec() == 0
    assert window.exit_approved and window.restart_requested == restart


if __name__ == "__main__":
    simulate(*sys.argv[1:])
