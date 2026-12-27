"""Targeted Qt input for F1–F4. No OS mouse movement, global hooks or clipboard access."""
import json

from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QInputMethodEvent, QKeyEvent, QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from qa.sample_flows import DESKTOP_SAMPLE, prepared_draft
from qa.surface import SurfaceHarness


class Usability(SurfaceHarness):
    def setUp(self):
        super().setUp()
        self.js(DESKTOP_SAMPLE)
        QTest.qWait(240)
        self.actions = []

    def tap(self, selector):
        """Use the actual center after layout. Never scroll, focus or click via JS here."""
        point = self.js("""
          const target=el(%s),b=target.getBoundingClientRect();
          const x=Math.round(b.x+b.width/2),y=Math.round(b.y+b.height/2);
          if(!target.contains(document.elementFromPoint(x,y)))throw Error('Covered control');
          return [x,y];
        """ % json.dumps(selector))
        target = self.window.view.focusProxy()
        pos = QPoint(*point)
        global_point = target.mapToGlobal(pos)
        self.assertTrue(self.window.rect().contains(self.window.mapFromGlobal(global_point)), selector)
        for phase in (QEvent.MouseButtonPress, QEvent.MouseButtonRelease):
            buttons = Qt.LeftButton if phase == QEvent.MouseButtonPress else Qt.NoButton
            event = QMouseEvent(phase, QPointF(pos), QPointF(global_point),
                                Qt.LeftButton, buttons, Qt.NoModifier)
            QApplication.sendEvent(target, event)
        self.actions.append(selector)
        QTest.qWait(155)

    def key(self, key, modifiers=Qt.NoModifier):
        for phase in (QEvent.KeyPress, QEvent.KeyRelease):
            event = QKeyEvent(phase, key, modifiers)
            QApplication.sendEvent(self.window.view.focusProxy(), event)
        self.actions.append(key)
        QTest.qWait(120)

    def commit_text(self, value):
        event = QInputMethodEvent()
        event.setCommitString(value)
        QApplication.sendEvent(self.window.view.focusProxy(), event)
        self.actions.append("input")
        QTest.qWait(140)

    def test_mouse_excludes_second_file_before_commit(self):
        self.js(prepared_draft(self.store))
        QTest.qWait(260)
        self.tap("#drop summary")
        self.tap("#drop .sj-entry:nth-child(2) .sj-remove")
        self.assertEqual(len(self.actions), 2)
        self.assertEqual(self.js("return [queued.length,items.length,history.length]"), [2, 6, 0])
        self.tap('#drop .sj-purpose [data-purpose="1"]')
        self.tap('#drop [data-to="1"][data-mode="0"]')
        self.assertTrue(self.flush())
        files = [v for v in self.store.data['items'] if v.get('sourceRef')]
        self.assertEqual(len(files), 2)
        self.assertTrue(all(row['p'] == 1 and row['todo'] for row in files))
        self.assertTrue(all(row['captureNote'] == '外发前先换成蓝底再给客户确认。' for row in files))
        self.assertCountEqual([self.store.references.source(v['sourceRef']).read_bytes() for v in files],
                              [b'A' * (248 * 1024), b'X' * (620 * 1024)])

    def test_tab_enter_removes_then_restores_without_submit(self):
        self.js(prepared_draft(self.store))
        QTest.qWait(260)
        self.tap("#drop summary")
        self.key(Qt.Key_Tab)
        self.key(Qt.Key_Tab)
        self.assertEqual(self.js("return document.activeElement.dataset.index"), "1")
        self.key(Qt.Key_Return)
        self.assertEqual(self.js("return [document.activeElement.dataset.cmd,queued.length,items.length]"),
                         ["reviewUndo", 2, 6])
        self.key(Qt.Key_Return)
        self.assertEqual(self.js("return [document.activeElement.dataset.index,queued.length,items.length]"),
                         ["1", 3, 6])
        self.key(Qt.Key_Escape)
        self.assertEqual(self.js("return [drop.hidden,quickActive,items.length]"), [True, False, 6])

    def test_unfiled_to_project_then_undo(self):
        self.tap("#inboxEntry")
        self.tap('.sj-route[data-id="3"]')
        self.tap('#projectChooser [data-to="0"]')
        self.assertEqual(len(self.actions), 3)
        self.assertEqual(self.js("""
          return [items[2].p,items[2].todo,items[2].priority,el('.sj-badge').textContent];
        """), [0, True, "重要", "1"])
        self.tap("#toast button")
        self.assertEqual(self.js("return [items[2].p,el('.sj-badge').textContent]"), [-2, "2"])

    def test_menu_path_and_badge_target(self):
        self.tap("#inboxEntry .sj-badge")
        self.assertEqual(self.js("return popup.querySelectorAll('.sj-route').length"), 2)
        self.tap("#dismiss")
        self.tap("#pin")
        self.js("el('#menuInbox').scrollIntoView({block:'center'})")
        self.tap("#menuInbox")
        self.assertTrue(self.js("return menu.hidden && !popup.hidden && !!el('.sj-queue')"))
        self.tap("#dismiss")
        self.js("items=items.filter(v=>v.p!==-2);render()")
        self.assertTrue(self.js("return el('#inboxEntry').hidden && el('#menuInbox').hidden"))

    def test_dialog_tab_focus_and_menu_over_attachment_detail(self):
        self.js("""
          shelf.style.setProperty('--panel-w','860px');shelf.style.setProperty('--panel-h','764px');
          click('#find');input('#search input','蓝底');
        """)
        QTest.qWait(220)
        self.tap(".sj-hit")
        self.assertEqual(self.js("return document.activeElement.id"), "moveAttachment")
        self.key(Qt.Key_Tab)
        self.assertEqual(self.js("return document.activeElement.id"), "taskAttachment")
        self.tap("#pin")
        self.tap("#menuInbox")
        self.assertTrue(self.js("return menu.hidden && !!popup.querySelector('.sj-route')"))
        self.tap("#dismiss")
        self.tap(".sj-hit")
        self.tap("#taskAttachment")
        self.assertEqual(self.js("return document.activeElement.id"), "titleTask")
        self.key(Qt.Key_Tab)
        self.assertEqual(self.js("return document.activeElement.id"), "epPick")

    def test_search_to_move_and_task_from_file_detail(self):
        self.js("click('#find');input('#search input','蓝底')")
        self.tap(".sj-hit")
        self.tap("#moveAttachment")
        self.tap('#taskFind [data-to="2"]')
        self.assertEqual(self.js("return [items[0].p,el('#ep').value]"), [1, "2"])
        self.tap("#update")
        self.assertEqual(self.js("return [items[0].p,items[0].todo||false,items.length]"), [2, False, 6])
        self.tap("#toast [data-act=undo-edit]")
        self.tap(".sj-hit")
        self.tap("#taskAttachment")
        self.assertTrue(self.flush())
        self.assertTrue(self.js("""
          return !popup.hidden && !!el('#titleTask') && el('#toast').hidden &&
                 !el('#taskAttachment') && el('.capture-note').textContent.includes('蓝底');
        """))
        self.tap('[data-date="tomorrow"]')
        self.tap('#saveT')
        self.assertTrue(self.flush())
        rows = self.store.data["items"]
        self.assertEqual(len(rows), 6)
        self.assertEqual((rows[0]["id"], rows[0]["original"], rows[0]["todo"], rows[0]["p"]),
                         (1, "上一版封面.pdf", True, 1))
        self.assertTrue(rows[0].get("due"))

    def test_short_window_file_actions_preserve_real_copy(self):
        self.js("""
          shelf.style.setProperty('--panel-w','336px');shelf.style.setProperty('--panel-h','320px');
          const data=new DataTransfer();
          data.items.add(new File(['proof'],'样本.txt'));
          ingest(data,0,1);
        """)
        self.assertTrue(self.flush())
        QTest.qWait(180)
        self.js("el('#toast').hidden=true;detail(items[0])")
        QTest.qWait(240)
        self.assertTrue(self.js("""
          return !popup.textContent.includes('文件 本地文件') &&
            popup.scrollWidth<=popup.clientWidth+1 && !!popup.querySelector('[data-cmd=locate]') &&
            ['#copy','#write','#remove','#taskAttachment','#moveAttachment'].every(s=>!!el(s));
        """))
        self.tap("#taskAttachment")
        self.assertFalse(self.js("return !!items[0].todo"))
        self.tap("#saveT")
        self.assertTrue(self.flush())
        row = self.store.data['items'][0]
        self.assertTrue(row['todo'])
        self.assertEqual(self.store.resolve(row['attachment']).read_bytes(), b'proof')

    def test_all_six_common_targets_remain_visible_during_review(self):
        self.js(prepared_draft(self.store))
        QTest.qWait(250)
        self.tap("#drop summary")
        for removed in (False, True):
            if removed:
                self.tap("#drop .sj-entry:nth-child(2) .sj-remove")
            self.assertTrue(self.js("""
              const box=el('#drop .fbody').getBoundingClientRect();
              const groups=[...drop.querySelectorAll('.sj-pick-row')];
              const visible=node=>{
                const b=node.getBoundingClientRect();
                return b.top>=box.top-1 && b.bottom<=box.bottom+1 && b.left>=box.left-1 &&
                  b.right<=box.right+1 && node.contains(document.elementFromPoint(b.x+b.width/2,b.y+b.height/2));
              };
              return groups.length===2 && groups.every(group=>{
                const targets=[...group.querySelectorAll('[data-to][data-mode="0"]')];
                return targets.length===3 && targets.every(visible);
              });
            """))
        self.tap('#drop .sj-purpose [data-purpose="1"]')
        self.tap('#drop [data-to="2"][data-mode="0"]')
        self.assertTrue(self.flush())
        self.assertEqual([v["p"] for v in self.store.data["items"][:2]], [2, 2])
        self.assertTrue(all(v["todo"] for v in self.store.data["items"][:2]))

    def test_ctrl_f_chinese_input_expand_and_open(self):
        # Smoke windows never activate themselves. Establish the same initial
        # keyboard focus a user already typing in this panel would have.
        self.tap("#quick input")
        self.assertTrue(self.js("return document.hasFocus() && document.activeElement===q"))
        self.actions.clear()
        self.key(Qt.Key_F, Qt.ControlModifier)
        self.assertTrue(self.js("return document.activeElement===search && !el('#search').hidden"))
        self.commit_text("蓝底")
        self.assertEqual(self.js("return [...list.querySelectorAll('.sj-hit mark')].map(v=>v.textContent)"),
                         ["蓝底"])
        self.tap("#searchAllProjects")
        self.assertEqual(len(self.actions), 3)
        self.assertEqual(self.js("""
          return [search.value,project,list.querySelectorAll('.sj-hit').length];
        """), ["蓝底", -1, 2])
        self.tap("#list .sj-hit")
        self.assertTrue(self.js("return !popup.hidden && popup.textContent.includes(items[0].captureNote)"))
        self.key(Qt.Key_Escape)
        self.assertTrue(self.js("return popup.hidden && search.value==='蓝底'"))
        self.key(Qt.Key_Escape)
        self.assertTrue(self.js("return !search.value && !el('#search').hidden"))
        self.key(Qt.Key_Escape)
        self.assertTrue(self.js("return el('#search').hidden && isOpen()"))

    def test_set_due_date_in_two_clicks(self):
        self.js("selectP(-1);go(1);detail(items[2]);")
        QTest.qWait(220)
        self.tap('[data-date="tomorrow"]')
        date = self.js("return el('#ed').value")
        self.assertRegex(date, r'^\d{4}-\d\d-\d\d$')
        self.assertFalse(self.js("return !!items[2].due"))
        self.tap("#saveT")
        self.assertEqual(len(self.actions), 2)
        self.assertTrue(self.flush())
        task = self.store.data["items"][2]
        self.assertEqual((task["due"], task["priority"], task["p"]), (date, "重要", -2))
        self.assertFalse(task.get('done') or task.get('later'))

    def test_tab_choose_interrupt_restore_escape(self):
        self.js("selectP(-1);go(1);detail(items[2]);el('#ei').focus();")
        QTest.qWait(220)
        self.key(Qt.Key_Tab)
        self.assertEqual(self.js("return document.activeElement.dataset.date"), "today")
        self.key(Qt.Key_Tab)
        self.key(Qt.Key_Return)
        before = self.js("return [el('#titleTask').value,el('#ed').value,document.activeElement.dataset.date]")
        self.assertTrue(before[1])
        self.assertEqual(before[2], "tomorrow")
        self.js("sjDesktop.importText('打断编辑的第二个项目')")
        QTest.qWait(180)
        self.tap('#drop .cancel')
        self.assertEqual(self.js("""
          return [el('#titleTask').value,el('#ed').value,document.activeElement.dataset.date];
        """), before)
        self.key(Qt.Key_Escape)
        self.assertTrue(self.js("return !popup.hidden && !!el('#draftGuard') && !items[2].due"))
        self.tap('#draftGuard [data-act="draft-discard"]')
        self.assertTrue(self.js("return popup.hidden && !items[2].due && items.length===6"))
