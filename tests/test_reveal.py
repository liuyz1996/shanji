"""SJ-007. No live Shell calls, desktop automation or user data."""

import ctypes
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import unittest
from unittest.mock import Mock, patch

from PySide6.QtCore import QThreadPool

from shanji.desktop.collection_bridge import CollectionBridge
from shanji.desktop.storage_bridge import StorageBridge
from shanji.storage.references import LocalFile
from shanji.storage.workspace import Workspace
from shanji.windows import reveal


class Reveal(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.file = self.root / "演练, A & B #.pdf"
        self.file.write_bytes(b"%PDF-fixture")
        self.api = Mock()
        self.api.init.return_value = 0
        self.api.parse.side_effect = self.assign
        self.api.select.return_value = 0
        self.enterContext(
            patch.multiple(
                reveal,
                _initialize=self.api.init,
                _parse=self.api.parse,
                _select=self.api.select,
                _free=self.api.free,
                _uninitialize=self.api.close,
            )
        )

    @staticmethod
    def assign(name, context, pointer, flags, attributes):
        ctypes.cast(pointer, ctypes.POINTER(ctypes.c_void_p))[0] = 0x123400009999
        return 0

    def test_absolute_single_item_selection_and_cleanup(self):
        for result in (0, 1):
            with self.subTest(initialized=result):
                self.api.reset_mock()
                self.api.init.return_value = result
                self.assertTrue(reveal._select_file(LocalFile.inspect(self.file)))
                self.api.init.assert_called_once_with(None, 2)
                self.assertEqual(self.api.parse.call_args.args[0], str(self.file))
                item, count, children, flags = self.api.select.call_args.args
                self.assertEqual(
                    (item.value, count, children, flags), (0x123400009999, 0, None, 0)
                )
                self.api.free.assert_called_once_with(item)
                self.api.close.assert_called_once()
                self.assertEqual(
                    [c[0] for c in self.api.mock_calls],
                    ["init", "parse", "select", "free", "close"],
                )

    def test_failed_initialization_and_parse(self):
        self.api.init.return_value = -1
        file = LocalFile.inspect(self.file)
        self.assertFalse(reveal._select_file(file))
        self.api.parse.assert_not_called()
        self.api.close.assert_not_called()
        self.api.init.return_value = 1
        self.api.parse.side_effect = None
        for result in (-1, 0):
            self.api.parse.return_value = result
            self.assertFalse(reveal._select_file(file))
            self.api.select.assert_not_called()
            self.api.free.assert_not_called()
        self.assertEqual(self.api.close.call_count, 2)

    def test_replacement_during_shell_lookup_does_not_open(self):
        def replace(*args):
            self.file.rename(self.root / "before.pdf")
            self.file.write_bytes(b"unrelated")
            return self.assign(*args)

        self.api.parse.side_effect = replace
        self.assertFalse(reveal._select_file(LocalFile.inspect(self.file)))
        self.api.select.assert_not_called()
        self.api.free.assert_called_once()
        self.api.close.assert_called_once()

    def test_worker_does_not_keep_gui_busy_or_expose_the_path(self):
        pool = QThreadPool()
        self.addCleanup(pool.waitForDone)
        failed = Mock()
        self.api.select.side_effect = OSError(str(self.file))
        thread_ids = []
        self.api.init.side_effect = lambda *_: (
            thread_ids.append(threading.get_ident()) or 0
        )
        with self.assertLogs("shanji.windows.reveal", "WARNING") as logs:
            self.assertTrue(reveal.reveal_file(self.file, pool, failed))
            self.assertTrue(pool.waitForDone(5000))
        self.assertNotIn(threading.get_ident(), thread_ids)
        self.api.free.assert_called_once()
        self.api.close.assert_called_once()
        failed.emit.assert_called_once()
        self.assertNotIn(self.file.name, str(logs.output))

    def test_select_rejection_reports_failure(self):
        self.api.select.return_value = -1
        pool = QThreadPool()
        failed = Mock()
        self.assertTrue(reveal.reveal_file(self.file, pool, failed))
        self.assertTrue(pool.waitForDone(5000))
        failed.emit.assert_called_once()
        self.api.close.assert_called_once()
        self.api.free.assert_called_once()
        with patch.object(pool, "start", side_effect=RuntimeError):
            self.assertFalse(reveal.reveal_file(self.file, pool, failed))

    def test_bridge_revalidates_source_and_copy_and_passes_file_not_folder(self):
        store = Workspace(self.root / "workspace")
        self.addCleanup(store.close)
        source = CollectionBridge(None, store.references)
        storage = StorageBridge(store, None)
        key = store.references.offer(LocalFile.inspect(self.file))["ref"]
        token = storage.begin("演练.txt")
        self.assertTrue(storage.write(token, "YWJj", True))
        state = {
            "version": 1,
            "projects": ["test"],
            "items": [
                {
                    "id": 1,
                    "t": "file",
                    "p": 0,
                    "k": "file",
                    "sourceRef": key,
                    "attachment": token,
                }
            ],
            "tab": 0,
            "project": 0,
            "history": [],
            "serial": 2,
            "mod": "Alt",
            "pinnedIds": [],
            "usedIds": [],
        }
        store.save(json.dumps(state))
        copy = store.resolve(token)
        with (
            patch(
                "shanji.desktop.collection_bridge.reveal_file", return_value=True
            ) as original,
            patch(
                "shanji.desktop.storage_bridge.reveal_file", return_value=True
            ) as saved,
        ):
            self.assertTrue(source.locateSource(key))
            self.assertTrue(storage.locate(token))
            self.assertEqual(original.call_args.args[0], self.file)
            self.assertEqual(saved.call_args.args[0], copy)
            self.file.rename(self.root / "moved.pdf")
            self.file.write_bytes(b"different")
            copy.write_bytes(b"wrong-sized")
            self.assertFalse(source.locateSource(key))
            self.assertFalse(storage.locate(token))
            self.assertFalse(storage.locate("../"))
            original.assert_called_once()
            saved.assert_called_once()
            self.api.init.assert_not_called()
