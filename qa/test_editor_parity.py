"""Edit and undo with real Qt controls over an isolated generated workspace."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtTest import QTest

from qa.surface import SurfaceHarness
from shanji.storage.references import LocalFile
from shanji.storage.workspace import Workspace


class RecordEditor(SurfaceHarness):
    def wait_for(self, expr):
        for _ in range(100):
            if self.js("return !!(" + expr + ")"):
                return
            QTest.qWait(20)
        self.fail(expr)

    def test_text_edit_route_task_favorite_memo_are_one_commit(self):
        self.js("""
          add(asText('电源 12V'),0,true);render();detail(items[0]);
          input('#edit','电源 5V');click('#epPick');click('#taskFind [data-to="1"]');
          click('#recordFields [data-purpose="1"]');click('#recordStar');
          input('#ed','周三');input('#memo','等待样品');
        """)
        self.assertEqual(
            self.js("return [items[0].t,items[0].p,!!items[0].todo,!!items[0].star]"),
            ["电源 12V", 0, False, False],
        )
        self.js("click('#saveT')")
        self.assertTrue(self.flush())
        reopened = Workspace(self.store.folder)
        self.addCleanup(reopened.close)
        (row,) = reopened.data["items"]
        self.assertEqual(
            [row[k] for k in ("t", "p", "todo", "star", "due", "memo", "originalText")],
            ["电源 5V", 1, True, True, "周三", "等待样品", "电源 12V"],
        )
        self.assertEqual(reopened.data["history"][0]["value"]["memo"], "等待样品")
        self.js("click('#toast [data-act=undo-edit]')")
        self.assertTrue(self.flush())
        (row,) = self.store.data["items"]
        self.assertEqual(row["p"], 0)
        self.assertEqual(row["t"], "电源 12V")
        self.assertFalse(
            any(k in row for k in ("todo", "star", "memo", "due", "originalText"))
        )

    def test_task_to_data_edit_has_history_and_undo(self):
        self.js("""
          add(asText('测试任务'),1,true);
          items[0].done=true;detail(items[0]);input('#titleTask','要求已变');
          click('#recordFields [data-purpose="0"]');click('#update');
        """)
        self.assertTrue(self.flush())
        self.assertEqual(
            self.js("return [items[0].t,items[0].todo,history.length]"),
            ["要求已变", False, 2],
        )
        self.js("click('#toast [data-act=undo-edit]')")
        self.assertEqual(
            self.js("return [items[0].t,items[0].done,items[0].todo]"),
            ["测试任务", True, True],
        )

    def test_modal_cancel_loses_no_edited_fields_or_original(self):
        self.js("""
          add(asText('原始消息'),0,true);detail(items[0]);click('#recordStar');
          click('#epPick');click('#taskFind [data-to="1"]');
          click('#dismiss');click('[data-act=draft-continue]');
        """)
        self.assertEqual(
            self.js("return [el('#recordStar').ariaPressed,el('#ep').value]"),
            ["true", "1"],
        )
        self.js("click('#dismiss');click('[data-act=draft-discard]')")
        self.assertEqual(
            self.js("return [items[0].p,!!items[0].star,history.length]"), [0, False, 1]
        )

    def test_linked_original_memo_survives_interrupted_edit(self):
        folder = Path(self.enterContext(TemporaryDirectory()))
        original = folder / "测试文档.pdf"
        original.write_bytes(b"%PDF-fixture")
        ref = self.store.references.offer(LocalFile.inspect(original))
        self.js(
            """
          add({k:'file',sourceRef:%s,t:'测试文档.pdf'},0,true);
          detail(items[0]);input('#memo','合同条款 <input id="untrusted">');
          window.savedField=el('#memo');
          sjDesktop.importText('另一个项目的消息');sjDesktop.dismissPicker();
        """
            % json.dumps(ref["ref"])
        )
        self.assertTrue(self.js("return !popup.hidden && savedField===el('#memo')"))
        self.js("click('#update')")
        self.assertTrue(self.flush())
        (row,) = self.store.data["items"]
        self.assertIn("合同条款", row["memo"])
        self.assertEqual(self.store.references.source(row["sourceRef"]), original)
        self.assertEqual(original.read_bytes(), b"%PDF-fixture")
        self.assertEqual(list(folder.iterdir()), [original])
        self.assertTrue(
            self.js(
                "detail(items[0]);return !el('#untrusted') && el('#memo').value===items[0].memo"
            )
        )

    def test_completion_undo_and_restore_keeps_due_date(self):
        for done in (False, True):
            self.js(
                "items=[];add({...asText('待办'),due:'周三'},1,true);items[0].done="
                + json.dumps(done)
                + ";go(1)"
            )
            self.js("click('#list .check')")
            self.assertEqual(self.js("return items[0].done"), not done)
            self.js("click('#toast [data-act=undo-check]')")
            self.assertTrue(self.flush())
            (row,) = self.store.data["items"]
            self.assertEqual((row["done"], row["due"]), (done, "周三"))

    def test_edit_and_removal_make_searchable_snapshots(self):
        self.js("""
          add(asText('旧记录'),0,true);detail(items[0]);input('#edit','新记录');
          click('#update');detail(items[0]);click('#remove');
        """)
        self.assertTrue(self.flush())
        self.assertEqual(
            self.js("return history.map(h=>h.t)"), ["新记录", "新记录", "旧记录"]
        )
        self.assertTrue(
            self.js("return history[0].src.includes('移除') && items.length===0")
        )
        self.js("click('#toast button')")
        self.assertTrue(self.flush())
        self.assertEqual(self.store.data["items"][0]["t"], "新记录")

    def test_nested_virtual_project_cancel_leaves_no_empty_project(self):
        for fresh in (False, True):
            with self.subTest(fresh=fresh):
                self.js(
                    "go(1);click('[data-new=\"0\"]');input('#titleTask','准备样品')"
                    if fresh
                    else "add(asText('客户需求'),0,true);detail(items[0])"
                )
                self.js("""
                  click('#epPick');
                  input('#taskFind input','新客户 / 电源 / 试制');
                  click('#taskFind [data-cmd=create]');
                """)
                self.assertEqual(self.js("return projects.length"), 50)
                self.assertIn("新客户", self.js("return el('#epPick').textContent"))
                self.js("click('#dismiss');click('[data-act=draft-discard]')")
                self.assertTrue(self.flush())
                self.assertEqual(len(self.store.data["projects"]), 50)
        self.js("""
          detail(items[0]);click('#epPick');click('#taskFind [data-cmd=new]');
          input('#taskFind #projectName','新客户 / 电源 / 试制');click('#okProject');
        """)
        self.assertEqual(self.js("return projects.length"), 50)
        self.js("click('#update')")
        self.assertTrue(self.flush())
        self.assertEqual(
            self.store.data["projects"][-3:],
            ["新客户", "新客户 / 电源", "新客户 / 电源 / 试制"],
        )
        self.assertEqual(self.store.data["items"][0]["p"], 52)

    def test_unstar_task_keeps_purpose_and_shows_only_toolbar_undo(self):
        self.js(
            "add(asText('核对项目'),1,true);items[0].star=true;go(1);click('#list [data-act=star]')"
        )
        self.assertTrue(self.flush())
        self.assertTrue(self.js("""
          return items[0].todo && !items[0].star && el('#toast').hidden &&
            el('#starReceipt').textContent.includes('已取消收藏') &&
            !!el('#starReceipt [data-act=undo-favorite]');
        """))

    def test_new_task_receipt_offers_current_task_purpose(self):
        self.js("putMany([asText('核对项目')],1,0)")
        self.assertTrue(self.flush())
        self.js("click('#toast .doit')")
        self.assertEqual(
            self.js("return el('#receiptRoute [aria-pressed=true]').textContent"),
            "待办",
        )
        self.js(
            """click('#receiptRoute [data-purpose="0"]');click('#projectChooser [data-to="1"]')"""
        )
        self.assertTrue(self.flush())
        self.assertEqual(
            self.js("return [items[0].p,!!items[0].todo,!!items[0].star]"),
            [1, False, False],
        )

    def test_attachment_memo_or_star_change_is_guarded_on_exit(self):
        self.js("""
          add({k:'file',t:'需求确认.pdf'},0,true);
          detail(items[0]);click('#recordStar');click('#pin');click('#quitApp');
        """)
        self.assertTrue(self.js("return !el('#quitConfirm').hidden && !items[0].star"))
        self.js(
            "click('#keepEditing');click('#recordStar');input('#memo','等确认');click('#pin');click('#quitApp')"
        )
        self.assertTrue(
            self.js("return !el('#quitConfirm').hidden && el('#memo').value==='等确认'")
        )
        self.js(
            "click('#keepEditing');click('#dismiss');click('[data-act=draft-discard]')"
        )

    def test_undo_does_not_replace_a_subsequent_edit(self):
        self.js("""
          add(asText('旧版本'),0,true);detail(items[0]);input('#edit','改过的版本');click('#update');
          items[0].t='另一次修改';click('#toast [data-act=undo-edit]');
        """)
        self.assertTrue(self.flush())
        self.assertEqual(self.store.data["items"][0]["t"], "另一次修改")
