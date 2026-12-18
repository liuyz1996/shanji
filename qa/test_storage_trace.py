"""Follow a failed save through retry, using only generated content."""
from contextlib import contextmanager
import logging
import re
import tempfile
import unittest
from unittest.mock import patch

from PySide6.QtTest import QTest

from qa.risk import document
from qa.surface import SurfaceHarness
from shanji.desktop.storage_bridge import StorageBridge
from shanji.diagnostics import LOG, handler_for
from shanji.storage.workspace import Workspace


@contextmanager
def record(store):
    path = store.folder / "storage-trace.log"
    handler = handler_for(path)
    level = LOG.level
    LOG.setLevel(logging.DEBUG)
    LOG.addHandler(handler)
    try:
        yield path
    finally:
        LOG.removeHandler(handler)
        LOG.setLevel(level)
        handler.close()


class StorageFailures(unittest.TestCase):
    def test_failure_stages_and_retry_do_not_expose_values(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Workspace(directory)
            try:
                bridge = StorageBridge(store, None)
                with record(store) as path:
                    store.db.execute("PRAGMA query_only=ON")
                    for body in ("secret-body", '{"version":"secret-version"}', document("secret-text")):
                        bridge.startBatch()
                        self.assertFalse(bridge.save(body))
                        bridge.failBatch()
                    store.db.execute("PRAGMA query_only=OFF")
                    bridge.startBatch()
                    self.assertTrue(bridge.save(document("secret-text")))
                trace = path.read_text("utf-8")
                self.assertEqual(re.findall(r"stage_failed stage=(\w+)", trace),
                                 ["decode", "validate", "sqlite"])
                self.assertIn("workspace.commit", trace)
                self.assertIn("check_ms=", trace)
                self.assertIn("sql_ms=", trace)
                self.assertNotIn("secret-", trace)
                self.assertNotIn(directory, trace)
            finally:
                store.close()


class StorageTrace(SurfaceHarness):
    def test_multipart_retry_and_commit_share_an_operation(self):
        self.assertTrue(self.flush())
        append = self.store.append

        def interrupt(token, data, final):
            if final:
                raise OSError(28, "private-failure", "private-source.txt")
            append(token, data, final)

        with record(self.store) as path:
            with patch.object(self.store, "append", side_effect=interrupt):
                self.js("""
                  const files = new DataTransfer();
                  files.items.add(new File(['private-body'.repeat(70000)],'private-file.txt'));
                  ingest(files, 0, 0);
                  window.qaFailed = null;
                  flushWorkspace().then(ok => window.qaFailed = !ok);
                """)
                # Calling flush again from Python could start a second attempt
                # if the first failed before the JS callback was delivered.
                for _ in range(150):
                    failed = self.js("return window.qaFailed")
                    if failed is not None:
                        break
                    QTest.qWait(20)
                self.assertTrue(failed)
            self.assertFalse(self.store.pending)
            self.js("click('#toast [data-retry]')")
            self.assertTrue(self.flush())
            self.assertTrue(self.flush())  # A no-op must not start another batch.
        trace = path.read_text("utf-8")
        self.assertNotIn("private-", trace)
        self.assertNotIn(self.store.data["items"][0]["attachment"], trace)
        self.assertIn("attachment.write_failed file_no=1 chunk=2", trace)
        self.assertIn("status=aborted chunks=1", trace)
        self.assertIn("status=ok chunks=2", trace)
        batches = re.findall(r"op=(save-\d+) .*workspace.batch_start", trace)
        self.assertEqual(len(batches), 2)
        first, second = batches
        self.assertNotEqual(first, second)
        failed_trace = "\n".join(s for s in trace.splitlines() if f"op={first} " in s)
        retry_trace = "\n".join(s for s in trace.splitlines() if f"op={second} " in s)
        for key in ("attachment.begin", "attachment.write_failed", "attachment.end", "workspace.retry_pending"):
            self.assertIn(key, failed_trace)
        for key in (f"workspace.retry after={first}", "attachment.begin", "attachment.commit", "workspace.commit"):
            self.assertIn(key, retry_trace)
