"""Targeted Qt input for F1–F4. No OS mouse movement, global hooks or clipboard access."""
import json

from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QInputMethodEvent, QKeyEvent, QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from qa.sample_flows import DESKTOP_SAMPLE, DRAFT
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
        self.js(DRAFT)
        QTest.qWait(260)
        self.tap("#drop summary")
        self.tap("#drop .sj-entry:nth-child(2) .sj-remove")
        self.assertEqual(len(self.actions), 2)
        self.assertEqual(self.js("return [queued.length,items.length,history.length]"), [2, 6, 0])
        self.tap('#drop [data-to="1"][data-mode="1"]')
        self.assertTrue(self.flush())
        files = [v for v in self.store.data['items'] if v.get('attachment')]
        self.assertEqual(len(files), 2)
        self.assertTrue(all(row['p'] == 1 and row['todo'] for row in files))
        self.assertTrue(all(row['captureNote'] == '外发前先换成蓝底再给客户确认。' for row in files))
        self.assertCountEqual([self.store.resolve(v['attachment']).read_bytes() for v in files],
                              [b'A' * (248 * 1024), b'X' * (620 * 1024)])

    def test_tab_enter_removes_then_restores_without_submit(self):
        self.js(DRAFT)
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
        self.assertTrue(self.js("return popup.hidden && !items[2].due && items.length===6"))
