"""Cross-customer integrity: generated test data, no native input or global clipboard."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from PySide6.QtTest import QTest

from qa.surface import SurfaceHarness
from shanji.storage.references import LocalFile
from shanji.storage.workspace import Workspace


class BatchIntegrity(SurfaceHarness):
    def setUp(self):
        super().setUp()
        self.area = Path(self.enterContext(TemporaryDirectory()))
        self.js("""
          projects=['甲客户','乙客户','丙客户']; pinnedIds=[0,1,2];usedIds=[];
          syncKeys();selectP(0);go(0);
        """)

    def saved(self):
        self.assertTrue(self.flush())
        view = Workspace(self.store.folder)
        try:
            return view.data
        finally:
            view.close()

    def offer(self, owner):
        path = self.area / owner / "同名报价.pdf"
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(b"%PDF-synthetic")
        return self.store.references.offer(LocalFile.inspect(path))

    def present(self, *files):
        self.js("sjDesktop.importFiles({files:" + json.dumps(files) + "})")
        for _ in range(100):
            if self.js("return !!el('#switchFolders')"):
                self.js("click('#switchFolders')")
                return
            QTest.qWait(15)
        self.fail("Folder/project switch unavailable")

    def test_tagged_message_is_not_an_implicit_caption_for_another_customer(self):
        self.js("""
          sjDesktop.importText('甲客户内部报价');sjDesktop.importText('乙客户接口');sjDesktop.importText('丙客户交期');
          el('#drop .sj-review').open=true;click('.sj-clients');
          [...drop.querySelectorAll('.sj-client')].forEach((f,i)=>{
            f.value=projects[i];f.dispatchEvent(new Event('change'));
          });
        """)
        self.present(self.offer("乙客户"))
        self.js("""
          const fields=[...drop.querySelectorAll('.sj-client')];
          const f=fields.at(-1);f.value='乙客户';f.dispatchEvent(new Event('change'));
          [...drop.querySelectorAll('.batch-only')].find(b=>b.textContent.startsWith('乙客户')).click();
          click('#drop [data-to="1"]');
        """)
        saved = self.saved()
        self.assertEqual(len(saved["items"]), 2)
        for card in [*saved["items"], *[h["value"] for h in saved["history"]]]:
            self.assertEqual(card["p"], 1)
            self.assertNotIn("甲客户内部报价", json.dumps(card, ensure_ascii=False))
        self.assertEqual(
            self.js("return queued.map(v=>v.t)"), ["甲客户内部报价", "丙客户交期"]
        )
        self.js("click('#drop .cancel')")

    def test_single_capture_preserves_file_caption(self):
        self.js("sjDesktop.importText('本轮规格')")
        self.present(self.offer("甲客户"))
        self.js("""click('#drop [data-to="0"]')""")
        saved = self.saved()
        self.assertEqual(saved["items"][0]["captureNote"], "本轮规格")
        self.assertEqual(len(saved["items"]), 1)

    def test_replacement_file_cannot_capture_a_remaining_labelled_message(self):
        self.js("""
          sjDesktop.importText('甲的价格');sjDesktop.importText('乙的消息');
          el('#drop .sj-review').open=true;click('.sj-clients');
          input('.sj-client','甲客户');
          click('.sj-entry:nth-child(2) .sj-remove');
        """)
        self.present(self.offer("乙客户"))
        self.assertEqual(
            self.js("return queued.map(v=>[v.t,v.captureNote||''])"),
            [["甲的价格", ""], ["同名报价.pdf", ""]],
        )
        self.js("click('#drop .cancel')")

    def test_mixed_import_reports_the_saved_subset_and_undo(self):
        self.js("""
          const dt=new DataTransfer();
          dt.items.add(new File(['ok'],'样本.txt',{type:'text/plain'}));
          dt.items.add(new File(['not image'],'坏图.png',{type:'image/png'}));
          sjDesktop.importText('');
          el('#drop .lead').dispatchEvent(new DragEvent('drop',{dataTransfer:dt,bubbles:true,cancelable:true}));
          click('#drop [data-to="1"]');
        """)
        self.assertEqual([r["t"] for r in self.saved()["items"]], ["样本.txt"])
        notice = self.js("return el('#toast').innerText")
        self.assertRegex(notice, r"已收\s*1")
        self.assertRegex(notice, r"(跳过|无效)\s*1")
        self.assertIn("查看", notice)
        self.js("click('#toast button:not(.doit)')")
        out = self.saved()
        self.assertEqual(out["items"], [])
        self.assertNotIn("坏图.png", json.dumps(out["history"], ensure_ascii=False))

    def test_bulk_undo_preserves_history_and_reports_reversal(self):
        self.js("putMany([asText('独立记录甲'),asText('独立记录乙')],0,0)")
        self.assertEqual(len(self.saved()["items"]), 2)
        self.js("click('#toast button:not(.doit)')")
        saved = self.saved()
        self.assertFalse(saved["items"])
        self.assertEqual(
            {h["t"] for h in saved["history"] if "撤销" in h["src"]},
            {"独立记录甲", "独立记录乙"},
        )

    def test_ambiguous_files_show_parent_in_review_but_not_snapshot(self):
        self.present(self.offer("甲目录"), self.offer("乙目录"))
        labels = self.js("""
          el('.sj-review').open=true;
          return [...drop.querySelectorAll('.sj-entry')].map(r=>[r.innerText,r.title,r.ariaLabel||''].join(' '));
        """)
        for hint, label in zip(["甲目录", "乙目录"], labels, strict=True):
            self.assertIn(hint, label)
            self.assertNotIn(str(self.area), label)
        self.js("""click('#drop [data-to="0"]')""")
        saved = self.saved()
        self.assertEqual(len(saved["items"]), 2)
        self.assertNotIn("parentLabel", json.dumps(saved))
        self.assertNotIn(str(self.area), json.dumps(saved, ensure_ascii=False))

    def test_unreadable_selection_keeps_first_capture_and_query(self):
        self.assertTrue(
            self.js("""
          sjDesktop.importText('待核对的原话');
          input('#drop .fsearch input','甲');
          sjDesktop.importClipboard({kind:'error',value:'selectionIncomplete'});
          sjDesktop.importClipboard({kind:'error',value:'selectionIncomplete'});
          return selected.t==='待核对的原话' && !items.length &&
            el('#drop .fsearch input').value==='甲' &&
            el('#drop #importHint')?.textContent.includes('完整') &&
            drop.querySelectorAll('#importHint').length===1;
        """)
        )
        self.js("click('#drop .cancel')")

    def test_stale_offer_in_project_batch_prunes_only_stale_records(self):
        self.present(self.offer("已移动"), self.offer("有效"))
        first = self.area / "已移动" / "同名报价.pdf"
        first.rename(first.with_name("模拟目录变更.pdf"))
        self.js("""click('#drop [data-to="0"]')""")
        saved = self.saved()
        (row,) = saved["items"]
        self.assertEqual(
            self.store.references.source(row["sourceRef"]).parent.name, "有效"
        )
        self.assertEqual(
            [h["value"]["sourceRef"] for h in saved["history"]], [row["sourceRef"]]
        )
        self.assertTrue(
            self.js(
                "return !el('#toast').hidden && /失效/.test(el('#toast').textContent)"
            )
        )
        self.js("click('#toast button:not(.doit)')")
        self.assertFalse(self.saved()["items"])

    def test_project_drop_into_tagged_list_requires_review(self):
        self.js("""
          sjDesktop.importText('不得误归档');sjDesktop.importText('另一组');
          el('.sj-review').open=true;click('.sj-clients');
          input('.sj-client','甲客户');
          const dt=new DataTransfer();
          dt.items.add(new File(['ok'],'乙的材料.txt',{type:'text/plain'}));
          el('#drop [data-to="1"]').dispatchEvent(new DragEvent('drop',
             {dataTransfer:dt,bubbles:true,cancelable:true}));
        """)
        self.assertTrue(
            self.js("""
          return queued.length===3 && !drop.hidden && el('.sj-review').open &&
            !queued.some(row=>row.captureNote);
        """)
        )
        self.assertEqual(self.saved()["items"], [])
        self.js("click('#drop .cancel')")

    def test_new_buttons_keep_mixed_customer_draft_until_explicit_merge(self):
        self.js("""
          sjDesktop.importText('甲方图纸');sjDesktop.importText('乙方预算');
          el('.sj-review').open=true;click('.sj-clients');
          [...drop.querySelectorAll('.sj-client')].forEach((f,i)=>{
            f.value=projects[i];f.dispatchEvent(new Event('change'));
          });
        """)
        for cmd, title in [("new", ""), ("create", "汇总材料")]:
            self.js(f"""
              input('#drop .fsearch input','{title}');
              el('.sj-review').open=false;
              click('#drop [data-cmd={cmd}]');
            """)
            self.assertTrue(
                self.js("""
                  return !drop.hidden && popup.hidden && el('.sj-review.by-client')?.open &&
                    el('.sj-client-groups [role=status]')?.innerText.includes('不同客户');
                """),
                cmd,
            )
            self.assertEqual(self.js("return queued.map(v=>v.t)"), ["甲方图纸", "乙方预算"])
            self.assertEqual(self.js("return el('#drop .fsearch input').value"), title)
            self.assertEqual(self.saved()["items"], [])
        self.js("click('.sj-clients');click('#drop [data-cmd=create]')")
        self.assertTrue(self.js("return !popup.hidden && !!el('#projectForm')"))
        self.js("el('#projectForm').requestSubmit()")
        saved = self.saved()
        self.assertEqual(len(saved["items"]), 2)
        for record in saved["items"]:
            self.assertEqual(saved["projects"][record["p"]], "汇总材料")

    def test_nested_customer_choice_rechecked_on_new_contents(self):
        self.js("""
          sjDesktop.importText('甲密');sjDesktop.importText('乙密');
          el('.sj-review').open=true;click('.sj-clients');
          [...drop.querySelectorAll('.sj-client')].forEach((f,i)=>{
            f.value=projects[i];f.dispatchEvent(new Event('change'));
          });
          click('.batch-only');sjDesktop.importText('丙密');
          el('.sj-review').open=true;
          const f=[...drop.querySelectorAll('.sj-client')].at(-1);
          f.value=projects[2];f.dispatchEvent(new Event('change'));
          const d=new DataTransfer();
          d.items.add(new File(['ok'],'甲.txt',{type:'text/plain'}));
          el('#drop [data-to="0"]').dispatchEvent(new DragEvent('drop',
            {dataTransfer:d,bubbles:true,cancelable:true}));
        """)
        self.assertFalse(self.saved()["items"])
        self.assertTrue(self.js("return queued.length===3 && el('.sj-review').open"))
        self.js("""click('#drop [data-to="0"]')""")
        self.assertFalse(self.saved()["items"])
        self.js("""
          [...drop.querySelectorAll('.batch-only')].find(b=>b.innerText.includes('丙客户')).click();
          click('#drop [data-to="2"]');
        """)
        saved = self.saved()
        self.assertEqual([(v["t"], v["p"]) for v in saved["items"]], [("丙密", 2)])
        self.assertEqual(
            self.js("return queued.map(i=>i.t).sort()"),
            sorted(["甲密", "乙密", "甲.txt"]),
        )
        self.js("click('#drop .cancel')")

    def test_duplicate_parent_names_show_shortest_distinct_suffix(self):
        (self.area / "甲").mkdir()
        (self.area / "乙").mkdir()
        self.present(self.offer("甲/data"), self.offer("乙/data"))
        for _ in range(75):
            labels = self.js("""
              el('.sj-review').open=true;
              return Array.from(drop.querySelectorAll('.sj-entry .sj-label'),e=>e.title);
            """)
            if labels[0] != labels[1]:
                break
            QTest.qWait(18)
        self.assertNotEqual(labels[0], labels[1])
        self.assertIn("甲", labels[0])
        self.assertNotIn(str(self.area), labels[0])
        self.js("click('#drop .cancel')")

    def test_retry_mixed_stale_batch_reports_only_actual_success(self):
        from unittest.mock import patch

        self.present(self.offer("暂留"), self.offer("成功"))
        path = self.area / "暂留" / "同名报价.pdf"
        path.rename(path.with_name("已移走.pdf"))
        self.assertTrue(self.flush())
        with patch(
            "shanji.storage.writer.commit_snapshot", side_effect=OSError("failure")
        ):
            with self.assertLogs("shanji", "ERROR"):
                self.js("""click('#drop [data-to="0"]')""")
                self.assertFalse(self.flush())
        self.js("click('#toast [data-retry]')")
        self.assertEqual(len(self.saved()["items"]), 1)
        self.assertTrue(
            self.js("""
          return /已收 1/.test(el('#toast').innerText) && !!el('#toast [data-act=view-saved]') &&
            !!el('#toast button:not(.doit)');
        """)
        )
        self.js("click('#toast button:not(.doit)')")
        self.assertEqual(self.saved()["items"], [])
