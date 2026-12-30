"""UI 03.1 receipt checks on isolated Qt surfaces and generated customer data."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest

from qa.surface import SurfaceHarness
from shanji.storage.references import LocalFile
from shanji.storage.workspace import Workspace


class ReceiptScenarios(SurfaceHarness):
    def setUp(self):
        super().setUp()
        self.js("""
          if (document.body.classList.contains('library-mode')) click('#hide');
          projects[0]='青禾电器 / 智能照明';
          projects[1]='宏达科技 / 商务';
          shelf.style.setProperty('--panel-w','410px');
          shelf.style.setProperty('--panel-h','548px');
          q.value='';selectP(0);go(0);
        """)
        self.assertTrue(self.flush())

    def reopen(self):
        self.assertTrue(self.flush())
        restored = Workspace(self.store.folder)
        try:
            self.assertEqual(restored.data, self.store.data)
            return restored.data["items"]
        finally:
            restored.close()

    def center(self, target):
        point = self.js(
            """
          const b=%s,r=b.getBoundingClientRect();
          const x=Math.round(r.x+r.width/2),y=Math.round(r.y+r.height/2);
          return [x,y,b.contains(document.elementFromPoint(x,y))];
        """
            % target
        )
        self.assertTrue(point[2], target)
        return QPoint(*point[:2])

    def tap(self, point):
        target = self.window.view.focusProxy()
        local = target.mapFrom(self.window.view, point)
        QTest.mouseClick(target, Qt.LeftButton, Qt.NoModifier, local)
        QTest.qWait(120)
        self.assertTrue(self.flush())
        QTest.qWait(200)

    def test_ui07_fourth_original_center_is_still_a_star_and_undo_is_scoped(self):
        self.js("""
          const rows=['照明亮度','下载控制器','规格确认','下单提醒','样机测试'];
          for (const t of rows.reverse()) add({...asText(t),src:'微信'},0,true);
          render();input('#quick input','我正在写报价');
        """)
        self.assertTrue(self.flush())
        QTest.qWait(410)
        self.assertEqual(
            self.js("return [shelf.offsetWidth,shelf.offsetHeight]"), [410, 548]
        )
        star = "list.querySelectorAll('[data-act=star]')"
        fourth = self.center(star + "[3]")
        self.tap(self.center(star + "[0]"))
        self.assertTrue(
            self.js("""
          const box=el('.sj-tools #starReceipt');
          window.oldUndo=box.querySelector('button');
          return !!oldUndo && box.dataset.recordId===String(items[0].id)
            && box.role==='status' && box.ariaLive==='polite'
            && box.innerText.includes('已收藏') && el('#toast').hidden;
        """)
        )
        self.assertEqual(self.center(star + "[3]"), fourth)
        self.tap(fourth)
        self.assertTrue(
            self.js("""
          oldUndo.click();
          return !oldUndo.isConnected && items[0].star && items[3].star &&
            el('#starReceipt').dataset.recordId===String(items[3].id);
        """)
        )
        self.tap(self.center("el('#starReceipt button')"))
        rows = self.reopen()
        self.assertEqual([row["t"] for row in rows if row.get("star")], ["照明亮度"])
        self.assertEqual(
            self.js("return [list.scrollTop,q.value,el('#starReceipt').hidden]"),
            [0, "我正在写报价", True],
        )

    def test_ui07_switching_windows_expires_the_old_undo(self):
        self.js("add(asText('旧回执'),0,true);render();click('article [data-act=star]')")
        self.assertTrue(self.flush())
        self.js("window.qaOldUndo=el('#starReceipt button');click('#sjSwitch')")
        QTest.qWait(480)
        self.assertTrue(self.js("""
          qaOldUndo.click();
          return document.body.classList.contains('library-mode') && items[0].star &&
            el('#starReceipt').hidden && !qaOldUndo.isConnected;
        """))
        self.js("click('#hide')")
        QTest.qWait(420)

    def test_ui19_existing_failure_survives_new_project_warning_and_cancel(self):
        self.js("add(asText('测试资料'),0,true);render()")
        self.assertTrue(self.flush())
        with patch.object(self.store,'save',side_effect=OSError('no write')), self.assertLogs('shanji','ERROR'):
            self.js("click('article [data-act=star]')")
            self.assertFalse(self.flush())
            self.assertTrue(self.js("""
              const original=el('#toast [data-retry]');
              sjDesktop.importText('测试消息');click('#drop [data-cmd=new]');
              input('#projectName','新项目');
              for(let i=0;i<2;i++)sjDesktop.importClipboard({kind:'error',value:'busy'});
              const safe=el('#projectName').value==='新项目' && el('#projectImportHint').innerText.includes('忙') &&
                popup.querySelectorAll('#projectImportHint').length===1;
              sjDesktop.dismissPicker();msg('提示');
              return safe && original.isConnected && !el('#toast').hidden;
            """))
        self.js("click('#toast [data-retry]')")
        rows=self.reopen()
        self.assertEqual(len(rows),1)
        self.assertTrue(rows[0]['star'])

    def test_ui07_detached_or_replaced_command_cannot_undo_another_edit(self):
        self.js(
            "add(asText('客户报价'),0,true);render();click('#list [data-act=star]')"
        )
        self.assertTrue(self.flush())
        self.assertTrue(
            self.js("""
          const stale=el('#starReceipt button');
          detail(items[0]);input('#edit','客户报价第二版');click('#update');stale.click();
          return !stale.isConnected && el('#starReceipt').hidden && items[0].star &&
            items[0].t==='客户报价第二版';
        """)
        )
        self.assertTrue(self.flush())
        self.js("""
          for(let i=0;i<3;i++) click('#list [data-act=star]');
        """)
        self.assertTrue(self.flush())
        self.assertTrue(
            self.js("""
          const stale=el('#starReceipt button');
          if (!stale || !el('#starReceipt').textContent.includes('已取消收藏')) return false;
          go(1);stale.click();
          return !stale.isConnected && el('#starReceipt').hidden && !items[0].star;
        """)
        )
        (saved,) = self.reopen()
        self.assertEqual(saved["t"], "客户报价第二版")
        self.assertFalse(saved.get("star"))

    def test_ui10_cross_customer_preserves_query_caret_scroll_and_draft(self):
        self.js("""
          for(let i=0;i<16;i++)add({...asText('照明进展 '+i),src:'微信'},0,true);
          render();input('#quick input','青禾方案写到一半');
          click('#find');input('#search input','照明');
          search.focus();search.setSelectionRange(0,1);list.scrollTop=205;
        """)
        self.assertTrue(self.flush())
        QTest.qWait(320)
        state = """
          return [project,tab,search.value,q.value,document.activeElement===search,
                  search.selectionStart,search.selectionEnd,list.scrollTop];
        """
        before = self.js(state)
        self.assertEqual(before[:7], [0, 0, "照明", "青禾方案写到一半", True, 0, 1])
        self.assertGreater(before[7], 100)
        self.js("sjDesktop.importText('中途取消');click('#drop .cancel')")
        self.assertEqual(self.js(state), before)
        receive = """
          sjDesktop.importText('电源改为 12V');
          click('#drop [data-purpose="1"]');click('#drop [data-to="1"][data-mode="0"]');
        """
        self.js(receive)
        self.assertTrue(self.flush())
        self.assertEqual(self.js(state), before)
        self.assertTrue(
            self.js("""
          const notice=el('#toast');
          return !notice.hidden && notice.innerText.includes('宏达科技') &&
            notice.innerText.includes('待办') && notice.innerText.includes('撤销') &&
            !!notice.querySelector('[data-act=reroute]') && !!notice.querySelector('[data-act=view-saved]');
        """)
        )
        self.js(receive)
        self.assertTrue(self.flush())
        self.assertEqual(self.js(state), before)
        self.assertTrue(self.js("return el('#toast').innerText.includes('未重复收取')"))
        self.js("click('#toast [data-act=view-saved]')")
        self.assertEqual(self.js("return [project,tab,items.length]"), [1, 1, 17])
        rows = self.reopen()
        self.assertEqual(
            [(r["t"], r["todo"]) for r in rows if r["p"] == 1], [("电源改为 12V", True)]
        )

    def test_ui11_reroute_three_choices_commit_once_and_undo_just_correction(self):
        self.js("""
          add({...asText('电源图'),p:1,explicit:true},2,true);
          putMany([asText('电源图')],0,0);
        """)
        self.assertTrue(self.flush())
        self.assertTrue(
            self.js("""
          click('#toast .doit');
          const choices=el('#receiptRoute .intentrow');
          const selected=()=>[...choices.querySelectorAll('button[aria-pressed=true]')];
          click('#receiptRoute [data-purpose="1"]');
          const second=selected().length===1 && selected()[0].dataset.purpose==='1';
          click('#receiptRoute [data-purpose="2"]');
          return second && selected().length===1 && selected()[0].dataset.purpose==='2' &&
            items.length===2 && !items[0].star && !items[0].todo && items[0].p===0;
        """)
        )
        self.assertTrue(
            self.js("""
          click('#projectChooser [data-to="1"]');
          return !popup.hidden && el('.route-status').textContent.includes('已有') && items[0].p===0;
        """)
        )
        self.js("""
          document.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true,cancelable:true}));
          click('#toast .doit');const first=el('#receiptRoute [data-purpose="0"]');
          first.focus();
          first.dispatchEvent(new KeyboardEvent('keydown',{key:'End',bubbles:true,cancelable:true}));
          click('#confirmRoute');
        """)
        self.assertTrue(self.flush())
        self.assertTrue(
            self.js("""
          return items[0].star && !items[0].todo && el('#toast').innerText.includes('撤销改动');
        """)
        )
        self.js("click('#toast button:not(.doit):not([data-act])')")
        saved = self.reopen()
        self.assertEqual(
            [(r["p"], bool(r.get("star"))) for r in saved], [(0, False), (1, True)]
        )
        self.assertNotEqual(saved[0]["id"], saved[1]["id"])

    def test_ui13_task_and_favorite_have_one_identity_and_independent_undo(self):
        self.js("""
          add({...asText('电源报价'),src:'邮件',due:'2027-01-18',priority:'重要'},1,true);
          go(1);click('#list [data-act=star]');
        """)
        self.assertTrue(self.flush())
        expected = self.js("return items[0].id")
        self.assertTrue(
            self.js("""
          go(2);
          if (+el('#list article').dataset.id!==items[0].id) return false;
          click('#list [data-act=check]');
          return items[0].star && items[0].done && items[0].todo;
        """)
        )
        self.assertTrue(self.flush())
        self.js(
            "click('#toast [data-act=undo-check]');go(1);click('#list [data-act=star]')"
        )
        self.assertTrue(self.flush())
        self.assertTrue(
            self.js("return !items[0].star && !items[0].done && items[0].todo")
        )
        self.js("click('#starReceipt [data-act=undo-favorite]')")
        (row,) = self.reopen()
        self.assertEqual(
            [row[x] for x in ("id", "p", "t", "src", "due", "priority")],
            [expected, 0, "电源报价", "邮件", "2027-01-18", "重要"],
        )
        self.assertTrue(row["star"] and row["todo"] and not row["done"])

    def test_ui14_last_favorite_undo_survives_empty_view_then_expires(self):
        self.js("add(asText('最后一项'),2,true);go(2);click('#list [data-act=star]')")
        self.assertTrue(self.flush())
        self.assertTrue(
            self.js("""
          return !el('#list article') && !!el('#blank') && !el('#starReceipt').hidden &&
            el('#starReceipt').innerText.includes('已取消收藏');
        """)
        )
        self.tap(self.center("el('#starReceipt button')"))
        self.assertTrue(
            self.js("return !!el('#list article') && items[0].star && tab===2")
        )
        self.js("click('#list [data-act=star]')")
        self.assertTrue(self.flush())
        # Keep the simulated pointer away from the control during the timeout.
        self.js("window.expiring=el('#starReceipt button')")
        self.tap(self.center("q"))
        self.assertFalse(
            self.js("return el('#starReceipt').matches(':hover,:focus-within')")
        )
        QTest.qWait(4630)
        self.assertTrue(
            self.js("""
          expiring.click();
          return el('#starReceipt').hidden && !expiring.isConnected && !items[0].star && tab===2;
        """)
        )
        (row,) = self.reopen()
        self.assertEqual(row["t"], "最后一项")
        self.assertFalse(row.get("star"))

    def test_ui19_failed_import_retry_preserves_single_item_and_destination(self):
        self.js("input('#quick input','未完成的青禾草稿')")
        with (
            patch.object(self.store, "save", side_effect=OSError("test only")),
            self.assertLogs("shanji.desktop.storage_bridge", "ERROR"),
        ):
            self.js("sjDesktop.importText('报价确认');click('#drop [data-to=\"1\"]')")
            self.assertFalse(self.flush())
            self.assertFalse(self.store.data["items"])
            self.js("click('#toast [data-retry]')")
            self.assertFalse(self.flush())
            self.assertTrue(
                self.js("""
              return !el('#toast').hidden && !!el('#toast [data-retry]') &&
                !el('#toast [data-act=reroute]') && el('#starReceipt').hidden && items.length===1;
            """)
            )
        self.js("click('#toast [data-retry]')")
        (row,) = self.reopen()
        self.assertEqual((row["p"], row["t"]), (1, "报价确认"))
        self.assertTrue(
            self.js("""
          return q.value==='未完成的青禾草稿' && project===0 &&
            !el('#toast [data-retry]') && !!el('#toast [data-act=reroute]');
        """)
        )

    def test_ui19_failed_star_does_not_hide_retry_or_announce_success(self):
        self.js("add(asText('第一条'),0,true);add(asText('第二条'),0,true);render()")
        self.assertTrue(self.flush())
        with (
            patch.object(self.store, "save", side_effect=OSError("test only")),
            self.assertLogs("shanji.desktop.storage_bridge", "ERROR"),
        ):
            self.js("click('#list [data-act=star]')")
            self.assertFalse(self.flush())
            self.assertTrue(
                self.js("""
              const oldRetry=el('#toast [data-retry]');
              list.querySelectorAll('[data-act=star]')[1].click();
              return oldRetry.isConnected && !el('#toast').hidden && el('#starReceipt').hidden;
            """)
            )
            self.assertFalse(self.flush())
            self.assertTrue(
                self.js("""
              return !el('#toast').hidden && !!el('#toast [data-retry]') &&
                el('#starReceipt').hidden && !el('#starReceipt button');
            """)
            )
            self.assertFalse(any(r.get("star") for r in self.store.data["items"]))
        self.js("click('#toast [data-retry]')")
        saved = self.reopen()
        self.assertEqual([r["star"] for r in saved], [True, True])
        self.assertTrue(
            self.js("""
          return el('#toast').hidden && !el('#toast [data-retry]') &&
            el('#starReceipt').dataset.recordId===String(items[1].id) &&
            el('#starReceipt').innerText.includes('已收藏');
        """)
        )

    def test_ui07_newer_edit_owns_both_undo_commands(self):
        self.js("add(asText('初稿'),0,true);render();click('#list [data-act=star]')")
        self.assertTrue(self.flush())
        self.js("""
          window.originalStar=el('#starReceipt button');
          detail(items[0]);input('#edit','第一次修订');click('#update');
          window.starInEditor=el('#toast [data-act=undo-favorite]');
          window.undoEdit=el('#toast [data-act=undo-edit]');
        """)
        self.assertTrue(self.flush())
        self.assertTrue(
            self.js("""
          const valid=starInEditor?.isConnected && undoEdit?.isConnected;
          detail(items[0]);input('#edit','终稿');click('#update');
          if (!valid) return false;
          originalStar.click();starInEditor.click();undoEdit.click();
          return !originalStar.isConnected && !starInEditor.isConnected &&
            !undoEdit.isConnected && !el('#toast').hidden && !el('#toast [data-act=undo-favorite]');
        """)
        )
        (row,) = self.reopen()
        self.assertEqual((row["t"], row["star"]), ("终稿", True))

    def test_ui11_obsolete_undo_cannot_remove_edited_record_or_restore_old_purpose(
        self,
    ):
        self.js("putMany([asText('初次收取')],0,0)")
        self.assertTrue(self.flush())
        self.js("""
          window.removeImport=el('#toast button:not(.doit):not([data-act])');
          click('#toast .doit');click('#receiptRoute [data-purpose="1"]');
          click('#projectChooser [data-to="1"]');
        """)
        self.assertTrue(self.flush())
        self.js("""
          window.correctBack=el('#toast button:not(.doit):not([data-act])');
          detail(items[0]);input('#titleTask','后续更新');click('#saveT');
          removeImport.click();correctBack.click();
        """)
        saved = self.reopen()
        self.assertEqual(
            [(r["t"], r["p"], r["todo"]) for r in saved], [("后续更新", 1, True)]
        )

    def offer_pdf(self, path):
        self.window.import_text(LocalFile.inspect(path))
        for _ in range(100):
            if self.js("return quickActive && !!el('#switchFolders')"):
                return
            QTest.qWait(25)
        self.fail("file destination chooser not ready")

    def test_ui19_retry_survives_interrupted_capture_and_original_is_never_copied(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        original = root / "报价.pdf"
        content = b"%PDF-synthetic sample" + b"0" * 1_000_001
        original.write_bytes(content)
        other = root / "另一个文件.pdf"
        other.write_bytes(b"%PDF-cancelled")
        self.js("input('#quick input','未完成报价，稍后核对')")
        self.offer_pdf(original)
        self.js("click('#switchFolders');click('#drop [data-purpose=\"2\"]')")
        with (
            patch(
                "shanji.storage.writer.commit_snapshot",
                side_effect=OSError("offline fixture"),
            ),
            self.assertLogs("shanji", "ERROR"),
        ):
            self.js("click('#drop [data-to=\"1\"]')")
            self.assertFalse(self.flush())
            self.assertFalse(self.store.data["items"])
            self.offer_pdf(other)
            self.js("click('#drop .cancel')")
            self.assertTrue(
                self.js("""
              return !quickActive && !el('#toast').hidden && !!el('#toast [data-retry]') &&
                items.length===1 && q.value==='未完成报价，稍后核对';
            """)
            )
        self.tap(self.center("el('#toast [data-retry]')"))
        (row,) = self.reopen()
        self.assertEqual((row["t"], row["star"], row["p"]), ("报价.pdf", True, 1))
        self.assertNotIn("attachment", row)
        self.assertEqual(self.store.references.source(row["sourceRef"]), original)
        self.assertEqual(original.read_bytes(), content)
        self.assertEqual(other.read_bytes(), b"%PDF-cancelled")
        self.assertTrue(
            self.js("""
          return el('#starReceipt').hidden && !el('#toast [data-retry]') &&
            el('#toast').innerText.includes('仅关联原件') && !!el('#toast [data-act=reroute]');
        """)
        )

    def test_ui19_cancel_favorite_and_duplicate_input_do_not_discard_retry(self):
        self.js("""
          add(asText('先收下'),0,true);
          add(asText('用于判重'),0,true);
          render();input('#quick input','核价');
        """)
        self.assertTrue(self.flush())
        with (
            patch.object(self.store, "save", side_effect=OSError("test only")),
            self.assertLogs("shanji.desktop.storage_bridge", "ERROR"),
        ):
            self.js("click('#list [data-act=star]')")
            self.assertFalse(self.flush())
            self.assertTrue(
                self.js("""
              sjDesktop.importText('中途取消');click('#drop .cancel');
              return !el('#toast').hidden && !!el('#toast [data-retry]');
            """)
            )
            self.assertTrue(
                self.js("""
              sjDesktop.importText('先收下');click('#drop [data-to="0"]');
              return items.length===2 && !el('#toast').hidden && !!el('#toast [data-retry]') &&
                el('#starReceipt').hidden && q.value==='核价';
            """)
            )
        self.js("click('#toast [data-retry]')")
        rows = self.reopen()
        self.assertEqual([r["t"] for r in rows if r.get("star")], ["用于判重"])
        self.assertEqual(len(rows), 2)
        self.assertTrue(self.js("return !!el('#starReceipt [data-act=undo-favorite]')"))
