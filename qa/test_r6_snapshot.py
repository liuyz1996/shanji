"""Large snapshot integrity, preview privacy and acknowledgements on isolated Qt."""

import json
from threading import Event
from unittest.mock import patch

from PySide6.QtTest import QTest

from qa.surface import SurfaceHarness
from shanji.storage.workspace import Workspace, commit_snapshot


class SnapshotRegression(SurfaceHarness):
    def setUp(self):
        super().setUp()
        self.js("paper.value=''")
        self.assertTrue(self.flush())

    def reopen(self):
        store = Workspace(self.store.folder)
        try:
            self.assertEqual(
                store.db.execute("PRAGMA integrity_check").fetchone(), ("ok",)
            )
            return store.data
        finally:
            store.close()

    def test_previews_excluded_without_changing_active_records(self):
        self.js("""
          items=Array.from({length:1200},(_,i)=>({id:i+1,k:'text',p:0,t:'演练'+i}));
          serial=1201;
          items[0]=Object.freeze({id:1,p:0,k:'img',t:'示意图',img:'blob:sample',
            memo:'"img": 这是原文',original:'逐字保留',meta:{other:12,img:'blob:nested'}});
          history=[
            {t:'旧记录',value:null},
            {t:'无快照'},
            {t:'历史截图',value:items[0]},
            {t:'多层',img:'blob:old',extra:[{img:'blob:deep',tag:'保留'}]}
          ];
          window.qaExpected=JSON.stringify({items,history},(k,v)=>k==='img'?undefined:v);
        """)
        self.assertTrue(self.flush())
        expected = json.loads(self.js("return qaExpected"))
        saved = self.reopen()
        self.assertEqual({k: saved[k] for k in expected}, expected)
        self.assertNotIn("blob:", json.dumps(saved))
        self.assertTrue(
            self.js("""
              return history[2].value===items[0] && items[0].img==='blob:sample' &&
                items[0].meta.img==='blob:nested' && history[3].extra[0].img==='blob:deep';
            """)
        )

    def exercise_waiting_writer(self, during):
        started, release = Event(), Event()
        committed = []

        def delayed(db, refs, files, body):
            started.set()
            if not release.wait(10):
                raise TimeoutError("synthetic writer not released")
            result = commit_snapshot(db, refs, files, body)
            committed.append(len(result[0]["paper"]))
            return result

        with patch("shanji.storage.writer.commit_snapshot", delayed):
            try:
                self.js("""
                  window.qaSerializations=0;
                  const stringify=JSON.stringify;
                  window.qaOriginalJSON=stringify;
                  JSON.stringify=function(value,...args){
                    if(value?.version===1 && value.projects===projects) qaSerializations++;
                    return stringify(value,...args);
                  };
                  paper.value='甲'.repeat(140000);
                  window.qaFlushResult=null;
                  flushWorkspace();
                """)
                for _ in range(150):
                    QTest.qWait(10)
                    if started.is_set():
                        break
                self.assertTrue(started.is_set(), "large body must use the worker")
                self.js(during + "flushWorkspace().then(ok=>qaFlushResult=ok)")
                release.set()
                for _ in range(160):
                    if self.js("return qaFlushResult") is not None:
                        break
                    QTest.qWait(10)
                self.assertTrue(self.js("return qaFlushResult"))
                return committed, self.js("return qaSerializations")
            finally:
                release.set()
                self.js("JSON.stringify=qaOriginalJSON;delete window.qaOriginalJSON")

    def test_waiting_for_ack_does_not_reserialize_identical_snapshot(self):
        commits, encodes = self.exercise_waiting_writer("flushWorkspace();")
        self.assertEqual(commits, [140000])
        self.assertEqual(encodes, 1)
        self.assertEqual(self.reopen()["paper"], "甲" * 140000)

    def test_reverting_to_the_previous_value_before_ack_is_an_edit(self):
        commits, encodes = self.exercise_waiting_writer("paper.value='';")
        self.assertEqual(commits, [140000])
        self.assertEqual(len(self.reopen()["paper"]), 0)
        self.assertEqual(encodes, 2)

    def test_in_place_edit_and_navigation_during_ack_survive_reopen(self):
        self.js("add(asText('样本'))")
        self.assertTrue(self.flush())
        commits, encodes = self.exercise_waiting_writer(
            "items[0].star=true;render();go(1);"
        )
        self.assertEqual(commits, [140000, 140000])
        self.assertEqual(encodes, 2)
        saved = self.reopen()
        self.assertTrue(saved["items"][0]["star"])
        self.assertEqual(saved["tab"], 1)

    def test_failed_ack_is_not_a_commit_and_can_retry_without_a_new_edit(self):
        with (
            patch(
                "shanji.storage.writer.commit_snapshot",
                side_effect=OSError("synthetic"),
            ),
            self.assertLogs("shanji.storage.writer", "ERROR") as log,
        ):
            self.js("paper.value='乙'.repeat(140000)")
            self.assertFalse(self.flush())
        self.assertIn("workspace.save_failed", log.output[0])
        self.assertEqual(self.reopen()["paper"], "")
        self.assertTrue(self.flush())
        self.assertEqual(self.reopen()["paper"], "乙" * 140000)
