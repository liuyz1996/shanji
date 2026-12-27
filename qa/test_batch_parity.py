"""Confirm only the chosen customer and preserve the remaining capture."""

import json
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtTest import QTest

from qa.surface import SurfaceHarness
from shanji.storage.references import LocalFile


class BatchParity(SurfaceHarness):
    def wait_for(self, expr):
        for _ in range(115):
            if self.js("return !!(" + expr + ")"):
                return
            QTest.qWait(23)
        self.fail(expr)

    def setUp(self):
        super().setUp()
        self.js("""
          projects=['宏达科技 / 门禁','青禾电器 / 智能照明','宏达科技 / 商务'];
          pinnedIds=[0,1,2];usedIds=pinnedIds.slice(); syncKeys();selectP(0);
        """)

    def group(self):
        self.js("""
          el('#drop .sj-review').open=true;
          click('#drop .sj-clients');
          const controls=drop.querySelectorAll('.sj-client');
          controls[0].value='宏达科技';controls[0].dispatchEvent(new Event('change'));
          controls[1].value='青禾电器';controls[1].dispatchEvent(new Event('change'));
          if(controls[2]){controls[2].value='宏达科技';controls[2].dispatchEvent(new Event('change'));}
          click('#drop .batch-only');
        """)

    def texts(self):
        self.js("""
          sjDesktop.importText('核对门禁');
          sjDesktop.importText('照明交期');
          sjDesktop.importText('门禁报价');
          input('#drop .fsearch input','宏达');
        """)
        self.group()

    def test_checked_subset_goes_straight_to_selected_project(self):
        self.js("""
          sjDesktop.importText('一');sjDesktop.importText('二');sjDesktop.importText('三');
          el('#drop .sj-review').open=true;click('.sj-clients');
          click('.sj-entry:nth-child(1) .sj-pick-entry');
          click('.sj-entry:nth-child(3) .sj-pick-entry');
        """)
        self.assertEqual(self.js("return queued.map(v=>v.t)"), ["一", "三"])
        self.js("""click('#drop [data-to="2"]')""")
        self.assertTrue(self.flush())
        self.assertEqual(
            self.js(
                "return [selected.t, items.map(v=>v.t).sort(),!!el('#batchProgress')]"
            ),
            ["二", sorted(["一", "三"]), True],
        )
        self.js("click('#drop .cancel')")

    def test_first_click_after_typing_keeps_the_same_group_button(self):
        state = self.js("""
          sjDesktop.importText('第一个客户');sjDesktop.importText('另一个客户');
          el('#drop .sj-review').open=true;click('.sj-clients');
          const field=el('.sj-client');field.focus();
          input('.sj-client','宏达');
          const b=el('.batch-only');
          b.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true}));
          field.dispatchEvent(new Event('change'));
          const stable=b===el('.batch-only');
          b.click();
          return [stable,selected.t,queued.length,!!el('#batchBack')];
        """)
        self.assertEqual(state, [True, "第一个客户", 1, True])
        self.js("click('#drop .cancel')")

    def test_optional_customer_label_lists_only_a_few_pinyin_matches(self):
        self.js("""
          for(let i=4;i<52;i++)projects.push('测试客户 '+i);
          syncKeys();
          sjDesktop.importText('一');sjDesktop.importText('二');
          el('#drop .sj-review').open=true;click('.sj-clients');
          el('.sj-client').focus();
        """)
        self.assertEqual(self.js("return el('#sjClientHints').options.length"), 3)
        self.js("input('.sj-client','hdkj')")
        self.assertTrue(
            self.js("""return el('#sjClientHints').options.length<=3 &&
          [...el('#sjClientHints').options].some(node=>node.value==='宏达科技')""")
        )
        self.assertFalse(self.js("return !!items.length"))
        self.js("click('#drop .cancel')")

    def test_collect_one_company_then_another(self):
        self.texts()
        self.assertEqual(
            self.js(
                """return [queued.map(v=>v.t),el('#drop .fsearch input').value,items.length]"""
            ),
            [["核对门禁", "门禁报价"], "宏达", 0],
        )
        self.js("""click('#drop [data-purpose="1"]');click('#drop [data-to="2"]')""")
        self.assertTrue(self.flush())
        self.wait_for(
            "quickActive && !drop.hidden && selected?.t==='照明交期' && el('#batchProgress')"
        )
        self.assertEqual(
            self.js(
                "return [items.length,items.every(v=>v.p===2&&v.todo),sjPicker.mode(),el('#drop .fsearch input').value]"
            ),
            [2, True, 0, ""],
        )
        self.js("""click('#drop [data-to="1"]')""")
        self.assertTrue(self.flush())
        self.assertEqual(
            self.js("return [items[0].p,items[0].t,!!items[0].todo,quickActive]"),
            [1, "照明交期", False, False],
        )
        self.assertEqual(len(self.store.data["items"]), 3)

    def test_return_to_whole_batch_restores_order_then_cancel(self):
        self.texts()
        self.js("click('#batchBack')")
        self.assertEqual(
            self.js("return queued.map(v=>v.t)"), ["核对门禁", "照明交期", "门禁报价"]
        )
        self.js("click('#drop .cancel')")
        self.assertTrue(self.flush())
        self.assertFalse(self.store.data["items"])

    def test_all_duplicates_in_group_keep_next_customer_open(self):
        self.js("for (const t of ['核对门禁','门禁报价']) add(asText(t),0,true)")
        self.texts()
        self.js("""click('#drop [data-to="0"]')""")
        self.wait_for(
            "!!el('#batchProgress') && el('#batchProgress').innerText.includes('跳过')"
        )
        self.assertEqual(
            self.js("return [quickActive,selected.t,items.length]"),
            [True, "照明交期", 2],
        )

    def test_partial_duplicate_count_and_undo_only_actual_additions(self):
        self.js("add(asText('甲'),0,true);putMany(['甲','乙','乙'].map(asText),0,0)")
        self.assertTrue(self.flush())
        self.wait_for("!el('#toast').hidden && el('#toast .doit')")
        self.assertIn("跳过重复 2 条", self.js("return el('#toast').innerText"))
        self.js("click('#toast button:not(.doit)')")
        self.assertTrue(self.flush())
        self.assertEqual([v["t"] for v in self.store.data["items"]], ["甲"])

    def test_copy_authorization_stays_with_explicitly_selected_file(self):
        folder = Path(self.enterContext(TemporaryDirectory()))
        target = folder / "仅关联目录"
        target.mkdir()
        self.store.references.add_root(target)
        files = []
        for name in ("项目甲.txt", "项目乙.txt", "合同.pdf"):
            file = folder / name
            file.write_bytes(b"%PDF-test" if file.suffix == ".pdf" else name.encode())
            files.append(self.store.references.offer(LocalFile.inspect(file)))
        self.js(
            "sjDesktop.importFiles({shortcut:true,files:" + json.dumps(files) + "})"
        )
        self.wait_for(
            "!!el('#folderSearch') && !!el('.folder-choice') && !!el('.sj-review')"
        )
        self.js("""
          click('#switchFolders');el('.sj-review').open=true;click('.sj-clients');
          click('.sj-entry:nth-child(1) .sj-pick-entry');
          click('#switchFolders');
        """)
        self.wait_for("!!el('#keepSmall') && !!el('.folder-choice')")
        self.js("""
          click('#keepSmall');
          click('.sj-entry:nth-child(2) .sj-pick-entry');
          click('.sj-entry:nth-child(1) .sj-pick-entry');
        """)
        self.assertEqual(
            self.js("return [el('#keepSmall').checked,selected.t]"),
            [False, "项目乙.txt"],
        )
        self.js("""
          click('.sj-entry:nth-child(3) .sj-pick-entry');
          click('.sj-entry:nth-child(2) .sj-pick-entry');
        """)
        self.assertTrue(
            self.js(
                "return !el('#keepSmall') && el('.folder-copy').innerText.includes('仅关联')"
            )
        )
        self.js("""
          click('.sj-entry:nth-child(2) .sj-pick-entry');
          click('.sj-entry:nth-child(3) .sj-pick-entry');
        """)
        self.assertFalse(self.js("return el('#keepSmall').checked"))
        self.js("click('#keepSmall');click('.folder-choice')")
        self.wait_for("!!el('#batchProgress')")
        self.assertTrue(self.flush())
        (row,) = self.store.data["items"]
        self.assertEqual(row["t"], "项目乙.txt")
        self.assertEqual(
            self.store.resolve(row["attachment"]).read_bytes(), "项目乙.txt".encode()
        )
        self.assertFalse(list(target.iterdir()))
        self.assertTrue(
            self.js("return !el('#keepSmall') || !el('#keepSmall').checked")
        )
        self.js("click('#drop .cancel')")

    def test_pending_file_offers_survive_customer_split(self):
        folder = Path(self.enterContext(TemporaryDirectory()))
        refs = []
        for name in ("门禁.pdf", "照明.pdf"):
            original = folder / name
            original.write_bytes(b"%PDF-" + name.encode())
            refs.append(self.store.references.offer(LocalFile.inspect(original)))
        self.js("sjDesktop.importFiles({shortcut:true,files:" + json.dumps(refs) + "})")
        self.wait_for("!!el('#drop .sj-review')")
        if self.js("return drop.classList.contains('folder-mode')"):
            self.js("click('#switchFolders')")
        self.group()
        self.js("""click('#drop [data-to="0"]')""")
        self.assertTrue(self.flush())
        self.wait_for("selected?.t==='照明.pdf'")
        self.js("""click('#drop [data-to="1"]')""")
        self.assertTrue(self.flush())
        self.assertEqual(
            {(v["t"], v["p"]) for v in self.store.data["items"]},
            {("门禁.pdf", 0), ("照明.pdf", 1)},
        )
        for row in self.store.data["items"]:
            self.assertNotIn("attachment", row)
            self.assertEqual(
                self.store.references.source(row["sourceRef"]), folder / row["t"]
            )

    def test_failed_half_batch_reports_retry_and_actual_commit(self):
        self.texts()
        with patch.object(self.store, "save", side_effect=OSError("QA failure")):
            self.js("""click('#drop [data-to="2"]')""")
            self.assertFalse(self.flush())
            self.assertTrue(
                self.js(
                    "return el('#batchProgress').innerText.includes('重试') && selected.t==='照明交期'"
                )
            )
        self.js("click('#batchProgress [data-act=retry-batch]')")
        self.assertTrue(self.flush())
        self.wait_for("el('#batchProgress').innerText.includes('已收 2 条')")
        self.assertEqual(len(self.store.data["items"]), 2)
        self.js("click('#drop .cancel')")

    def test_invalid_image_is_not_counted_as_collected(self):
        self.js("""
          const dt=new DataTransfer();
          dt.items.add(new File(['not an image'],'测试坏图.png',{type:'image/png'}));
          dt.items.add(new File(['text'],'其他客户.txt',{type:'text/plain'}));
          sjDesktop.importText('');
          el('#drop .lead').dispatchEvent(new DragEvent('drop',{dataTransfer:dt,bubbles:true,cancelable:true}));
        """)
        self.group()
        self.js("""click('#drop [data-to="0"]')""")
        self.assertTrue(self.flush())
        self.assertFalse(self.store.data["items"])
        self.assertTrue(
            self.js("""return el('#batchProgress').innerText.includes('已收 0 条') &&
          el('#batchProgress').innerText.includes('无效 1 条') && selected.t==='其他客户.txt'""")
        )
        self.js("click('#drop .cancel')")

    def test_interrupting_correction_then_cancel_or_commit_keeps_the_right_undo(self):
        self.js("putMany([asText('第一条')],0,0)")
        self.assertTrue(self.flush())
        self.js("""
          click('#toast .doit');click('#receiptRoute [data-purpose="1"]');
          input('#projectChooser input','青禾');sjDesktop.importText('另一条');sjDesktop.dismissPicker();
        """)
        self.assertTrue(
            self.js("""return !popup.hidden && el('#projectChooser input').value==='青禾' &&
          el('#receiptRoute [data-purpose="1"]').ariaPressed==='true'""")
        )
        self.js("""sjDesktop.importText('第二条');click('#drop [data-to="1"]')""")
        self.assertTrue(self.flush())
        self.assertTrue(self.js("return !popup.hidden && !!el('#receiptRoute')"))
        self.js("click('#dismiss')")
        self.wait_for("!el('#toast').hidden && el('#toast .doit')")
        self.js("click('#toast button:not(.doit)')")
        self.assertTrue(self.flush())
        self.assertEqual([row["t"] for row in self.store.data["items"]], ["第二条"])

    def test_two_corrections_then_three_undos(self):
        self.js("putMany(['甲','乙'].map(asText),0,0)")
        for target, mode in [(1, 1), (2, 2)]:
            self.assertTrue(self.flush())
            self.wait_for("!el('#toast').hidden && el('#toast .doit')")
            self.js(
                f"""click('#toast .doit');click('#popup [data-purpose="{mode}"]');click('#projectChooser [data-to="{target}"]')"""
            )
        for expected in [[1, True, False], [0, False, False], None]:
            self.assertTrue(self.flush())
            self.wait_for("!el('#toast').hidden && el('#toast .doit')")
            self.js("click('#toast button:not(.doit)')")
            self.assertEqual(
                self.js("return items.map(r=>[r.p,!!r.todo,!!r.star])"),
                [expected] * 2 if expected else [],
            )
        self.assertTrue(self.flush())
        self.assertFalse(self.store.data["items"])

    def test_purpose_then_undo_then_undo_original(self):
        self.js("putMany([asText('来源材料')],0,0)")
        self.assertTrue(self.flush())
        self.js("changeUse([items[0]],1,0)")
        self.assertTrue(self.flush())
        self.js("click('#toast button:not(.doit)')")
        self.assertTrue(self.flush())
        self.assertFalse(self.js("return !!items[0].todo"))
        self.wait_for("!el('#toast').hidden && el('#toast .doit')")
        self.js("click('#toast button:not(.doit)')")
        self.assertTrue(self.flush())
        self.assertFalse(self.store.data["items"])
