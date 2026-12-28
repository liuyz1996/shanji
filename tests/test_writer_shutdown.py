"""An in-flight save must finish before another desktop acquires the lock."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest import TestCase
from unittest.mock import patch

from PySide6.QtCore import QLockFile

from shanji.app import _release_workspace
from shanji.desktop.storage_bridge import StorageBridge
from shanji.storage.workspace import Workspace, commit_snapshot


def record(text):
    return json.dumps(
        {
            "version": 1,
            "projects": ["sample"],
            "items": [{"id": 1, "t": text, "p": 0, "k": "text"}],
            "history": [],
            "pinnedIds": [],
            "usedIds": [],
            "project": 0,
            "tab": 0,
            "serial": 2,
            "mod": "Alt",
        }
    )


class WriterShutdown(TestCase):
    def test_failed_renderer_cannot_leave_a_writer_behind_after_unlock(self):
        with TemporaryDirectory() as folder:
            path = str(Path(folder, "desktop.lock"))
            first = QLockFile(path)
            self.assertTrue(first.tryLock(0))
            store = Workspace(folder)
            storage = StorageBridge(store, None)
            started, closed = Event(), Event()
            sequence = []
            close_store = store.close

            def late_write(*args):
                started.set()
                # Simulate a worker still busy when the renderer stops sending ACKs.
                if closed.wait(0.2):
                    sequence.append("closed-too-soon")
                contender = QLockFile(path)
                if contender.tryLock(0):
                    contender.unlock()
                    sequence.append("unlocked-too-soon")
                result = commit_snapshot(*args)
                sequence.append("committed")
                return result

            def finish():
                closed.set()
                close_store()
                sequence.append("closed")

            with patch("shanji.storage.writer.commit_snapshot", late_write):
                storage.saveDeferred(7, record("previous-process"))
                self.assertTrue(started.wait(5))
                with patch.object(store, "close", side_effect=finish):
                    _release_workspace(storage, first)
                self.assertEqual(sequence, ["committed", "closed"])
                self.assertEqual(storage.writer.pool.activeThreadCount(), 0)

            second = QLockFile(path)
            self.assertTrue(second.tryLock(0))
            try:
                current = Workspace(folder)
                try:
                    self.assertEqual(current.data["items"][0]["t"], "previous-process")
                    current.save(record("new-process"))
                finally:
                    current.close()
            finally:
                second.unlock()

            reopened = Workspace(folder)
            try:
                self.assertEqual(reopened.data["items"][0]["t"], "new-process")
                self.assertEqual(
                    reopened.db.execute("PRAGMA integrity_check").fetchone(), ("ok",)
                )
            finally:
                reopened.close()
