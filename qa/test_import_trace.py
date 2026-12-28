"""Trace commands to confirmed content without customer payloads or file paths."""

import re
from threading import Event
from unittest.mock import patch

from PySide6.QtTest import QTest

from qa.surface import SurfaceHarness
from qa.test_storage_trace import record
from shanji.storage.workspace import commit_snapshot


class ImportTrace(SurfaceHarness):
    def setUp(self):
        super().setUp()
        self.js("paper.value=''")
        self.assertTrue(self.flush())
        path = self.store.folder / "storage-trace.log"
        self.start = path.stat().st_size if path.exists() else 0

    def read_results(self, logfile):
        text = logfile.read_bytes()[self.start :].decode("utf-8")
        self.assertNotIn("secret-", text)
        events = re.findall(r"op=(ui-\d+) .*web.activity event=import\d", text)
        results = re.findall(
            r"op=(save-\d+) .*workspace.import_result command=(ui-\d+) added=(\d+) submitted=(\d+)",
            text,
        )
        self.assertTrue(events)
        self.commit_numbers = re.findall(
            r"workspace.import_result .*commit_no=(\d+)", text
        )
        self.assertEqual(len(self.commit_numbers), len(results))
        self.assertEqual(events, [row[1] for row in results])
        for batch, *_ in results:
            self.assertRegex(text, "op=" + batch + r" .*workspace.commit ")
        return results

    def test_joint_save_keeps_both_commands_and_hides_rejected_content(self):
        with record(self.store) as path:
            self.js("""
              sjDesktop.importText('secret-item');click('#drop [data-to="0"]');
              const dt=new DataTransfer();
              dt.items.add(new File(['sample'],'secret-valid.txt',{type:'text/plain'}));
              dt.items.add(new File(['invalid'],'secret-invalid.png',{type:'image/png'}));
              sjDesktop.importText('');
              el('#drop .lead').dispatchEvent(new DragEvent('drop',
                {dataTransfer:dt,bubbles:true,cancelable:true}));
              click('#drop [data-to="1"]');
            """)
            self.assertTrue(self.flush())
        results = self.read_results(path)
        self.assertEqual([row[2:] for row in results], [("1", "1"), ("1", "2")])
        self.assertEqual(len(self.store.data["items"]), 2)
        self.assertEqual(len(set(self.commit_numbers)), 1)

    def test_failed_submit_is_only_confirmed_after_retry(self):
        with record(self.store) as path:
            with patch.object(
                self.store, "save", side_effect=OSError("secret-failure")
            ):
                self.js(
                    "sjDesktop.importText('secret-retry');click('#drop [data-to=\"1\"]')"
                )
                self.assertFalse(self.flush())
                self.assertNotIn(
                    b"workspace.import_result", path.read_bytes()[self.start :]
                )
            self.assertTrue(self.flush())
        results = self.read_results(path)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0][2:], ("1", "1"))

    def test_import_during_save_is_linked_only_to_its_own_snapshot(self):
        started, allow = Event(), Event()

        def delayed(*args):
            started.set()
            if not allow.wait(12):
                raise TimeoutError("synthetic writer not released")
            return commit_snapshot(*args)

        with (
            record(self.store) as path,
            patch("shanji.storage.writer.commit_snapshot", delayed),
        ):
            try:
                self.js("""
                  paper.value='A'.repeat(140000);
                  sjDesktop.importText('secret-A');click('#drop [data-to="0"]');
                """)
                for _ in range(200):
                    if started.is_set():
                        break
                    QTest.qWait(12)
                self.assertTrue(started.is_set())
                self.js(
                    "sjDesktop.importText('secret-B');click('#drop [data-to=\"1\"]')"
                )
            finally:
                allow.set()
            self.assertTrue(self.flush())
        self.assertEqual(
            [r[2:] for r in self.read_results(path)], [("1", "1"), ("1", "1")]
        )
        self.assertEqual(len(set(self.commit_numbers)), 2)
        self.assertEqual(len(self.store.data["items"]), 2)
