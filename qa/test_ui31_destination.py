"""03.1 overview notes use explicit single-use destinations and acknowledged saves."""
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from qa.surface import SurfaceHarness
from qa import test_usability as pointer
from shanji.storage.workspace import Workspace


class QuickDestination(SurfaceHarness):
    tap = pointer.Usability.tap
    key = pointer.Usability.key

    def setUp(self):
        super().setUp()
        self.actions = []
        self.window.cancel_exit()
        self.enterContext(patch.object(self.window, 'raise_'))
        self.enterContext(patch.object(self.window, 'activateWindow'))
        self.quit = self.enterContext(patch.object(QApplication, 'quit'))
        self.enterContext(patch.object(QMessageBox, 'warning'))
        self.js("""
          projects=['青禾电器 / 智能照明','宏达科技 / 商务','恒大电子 / 商务'];
          pinnedIds=[0,1,2];usedIds=[0,1,2];syncKeys();
          selectP(0);go(0);q.value='';click('#find');input('#search input','门禁');
          click('#searchAllProjects');input('#quick input','下周二跟进打样进度');
          window.toBuyer=()=>{
            click('#quickTarget');
            if (el('#projectChooser [data-cmd=overview]')) throw Error('overview cannot be a destination');
            click('#projectChooser [data-to="1"]');
          };
          window.noteView=()=>[project,tab,origin,search.value,q.value,el('#quickTarget').textContent];
        """)
        self.assertTrue(self.flush())

    def tearDown(self):
        self.js("""
          menu.hidden=popup.hidden=true;
          for(const id of [0,1,2]) {
            selectP(-1);go(id);q.value='';
            if (!el('#quickTarget').hidden) {
              click('#quickTarget');click('#projectChooser [data-cmd=none]');
            }
          }
          selectP(0);go(0);q.value='';
        """)
        super().tearDown()

    def test_target_only_moves_the_new_note_not_the_search(self):
        raw = '下周二跟进打样进度'
        self.assertEqual(self.js('return noteView()'), [-1, 0, '', '门禁', raw, '存到未分类'])
        self.js("q.focus();q.setSelectionRange(1,4)")
        self.tap('#quickTarget')
        self.js("input('#projectChooser input','宏达商务')")
        self.key(Qt.Key_Return)
        self.assertEqual(self.js("return [project,items.length,q.value,q.selectionStart,q.selectionEnd,"
                                 "document.activeElement===q,el('#quickTarget').title]"),
                         [-1, 0, raw, 1, 4, True, '存到宏达科技 / 商务，点击更换项目'])
        self.key(Qt.Key_Return)
        self.assertTrue(self.flush())
        self.assertEqual(self.js('return noteView()'), [-1, 0, '', '门禁', '', '存到未分类'])
        self.assertEqual([(i['p'], i['t']) for i in self.store.data['items']], [(1, raw)])
        self.js("input('#quick input','新的记录');el('#quick').requestSubmit()")
        self.assertTrue(self.flush())
        self.assertEqual([i['p'] for i in self.store.data['items']], [-2, 1])

    def test_cancel_and_separate_drafts_survive_a_round_trip(self):
        self.js("toBuyer();click('#quickTarget')")
        self.key(Qt.Key_Escape)
        self.assertTrue(self.js("return popup.hidden && el('#quickTarget').title.includes('宏达科技')"))
        self.js("""
          go(1);input('#quick input','单独的待办');
          click('#quickTarget');click('#projectChooser [data-to="2"]');
          selectP(0);input('#quick input','青禾待办');selectP(-1);
        """)
        self.assertEqual(self.js("return [q.value,el('#quickTarget').title]"),
                         ['单独的待办', '存到恒大电子 / 商务，点击更换项目'])
        self.js("el('#quick').requestSubmit();go(0)")
        self.assertTrue(self.flush())
        self.assertEqual(self.js("return [q.value,el('#quickTarget').title,items[0].p,items[0].todo]"),
                         ['下周二跟进打样进度', '存到宏达科技 / 商务，点击更换项目', 2, True])
        self.js("el('#quick').requestSubmit()")
        self.assertTrue(self.flush())
        self.assertEqual(self.js("go(1);return [q.value,el('#quickTarget').textContent]"), ['', '存到未分类'])
        self.assertEqual(self.js("selectP(0);const a=q.value;q.value='';return a"), '青禾待办')

    def test_retry_reuses_the_exact_row_and_keeps_its_target(self):
        self.js("toBuyer()")
        self.assertTrue(self.flush())
        with patch.object(self.store, 'save', side_effect=OSError('synthetic failure')), self.assertLogs('shanji','ERROR'):
            self.js("el('#quick').requestSubmit();el('#quick').requestSubmit()")
            self.assertFalse(self.flush())
            self.assertTrue(self.js("return !!el('#toast [data-retry]') && !el('#toast').hidden"))
            self.assertEqual(self.js("return [items.length,items[0].p,q.value,el('#quickTarget').disabled]"),
                             [1, 1, '下周二跟进打样进度', True])
            self.assertIn('宏达科技 / 商务',self.js("return el('#quickTarget').title"))
            self.assertTrue(self.js("click('#quickTarget');return popup.hidden && !el('#toast').hidden"))
            self.assertTrue(self.js("click('#projectChooser [data-to=\"2\"]');return sjQuickDestination()===1"))
            self.js("el('#quick').requestSubmit()")
            self.assertFalse(self.flush())
        self.js("click('#toast [data-retry]')")
        self.assertTrue(self.flush())
        self.assertEqual(self.js("return [items.length,q.value,el('#quickTarget').textContent]"), [1,'','存到未分类'])
        other = Workspace(self.store.folder)
        try:
            self.assertEqual([(r['p'],r['t']) for r in other.data['items']], [(1,'下周二跟进打样进度')])
        finally:
            other.close()

    def test_retry_on_quit_stays_bound_to_the_first_destination(self):
        self.js("toBuyer()")
        self.assertTrue(self.flush())
        with patch.object(self.store,'save',side_effect=OSError('blocked')), self.assertLogs('shanji','ERROR'):
            self.js("el('#quick').requestSubmit()")
            self.assertFalse(self.flush())
            self.js("click('#quickTarget');click('#projectChooser [data-to=\"1\"]');click('#pin');click('#quitApp')")
            self.assertIn('宏达科技 / 商务',self.js("return el('#quitHint').textContent"))
            self.js("click('#saveAndQuit')")
            QTest.qWait(140)
            self.quit.assert_not_called()
            self.assertTrue(self.js("return !!el('#toast [data-retry]') && menu.hidden && !!q.value"))
        self.js("click('#pin');click('#quitApp');click('#saveAndQuit')")
        for _ in range(120):
            QTest.qWait(20)
            if self.quit.called:
                break
        self.quit.assert_called_once()
        self.assertEqual([i['p'] for i in self.store.data['items']],[1])
        self.assertTrue(self.js("return !q.value && !el('#quickTarget').disabled"))

    def test_ack_does_not_clear_the_next_draft(self):
        self.js("""
          toBuyer();el('#quick').requestSubmit();
          input('#quick input','准备第二份报价');
          click('#quickTarget');click('#projectChooser [data-to="2"]');
        """)
        self.assertTrue(self.flush())
        self.assertEqual(self.js("return [items.length,items[0].p,q.value,el('#quickTarget').title]"),
                         [1,1,'准备第二份报价','存到恒大电子 / 商务，点击更换项目'])
        self.js("el('#quick').requestSubmit()")
        self.assertTrue(self.flush())
        self.assertEqual([i['p'] for i in self.store.data['items']], [2,1])

    def test_stale_target_is_not_silently_replaced_at_submit_or_quit(self):
        self.js("""
          toBuyer();[projects[1],projects[2]]=[projects[2],projects[1]];
          el('#quick').requestSubmit();click('#pin');click('#quitApp');
        """)
        self.assertEqual(self.js("return [items.length,q.value,el('#saveAndQuit').hidden,"
                                 "el('#quitHint').textContent.includes('重新选择')]"),
                         [0, '下周二跟进打样进度', True, True])
        self.js("click('#keepEditing');click('#quickTarget');click('#projectChooser [data-to=\"2\"]');"
                "el('#quick').requestSubmit()")
        self.assertTrue(self.flush())
        self.assertEqual([i['p'] for i in self.store.data['items']], [2])
        self.quit.assert_not_called()

    def test_save_and_quit_uses_the_visible_folder(self):
        self.js("toBuyer();click('#pin');click('#quitApp')")
        self.assertIn('「宏达科技 / 商务」的资料', self.js("return el('#quitHint').textContent"))
        self.js("click('#saveAndQuit')")
        for _ in range(140):
            if self.quit.called:
                break
            QTest.qWait(20)
        self.quit.assert_called_once()
        self.assertEqual([i['p'] for i in self.store.data['items']], [1])

    def test_history_is_a_note_only_and_favorites_are_not_tasks(self):
        self.js("go(3);input('#quick input','记忆补记');el('#quick').requestSubmit()")
        self.assertTrue(self.flush())
        self.assertEqual(self.js("return [el('#quickTarget').hidden,items.length,history[0].t]"),[True,0,'记忆补记'])
        self.js("go(2);input('#quick input','重要链接');toBuyer();el('#quick').requestSubmit()")
        self.assertTrue(self.flush())
        self.assertEqual(self.js("return [tab,items[0].p,!!items[0].todo,items[0].star]"),[2,1,False,True])
