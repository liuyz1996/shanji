"""Tray actions are real Qt commands. Never register a hook or read the clipboard."""
from unittest.mock import Mock, patch

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from qa.interactive_media import LocalSource
from qa.surface import SurfaceHarness
from shanji.app import Controller
from shanji.services.capture import CaptureService


class TrayViews(SurfaceHarness):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.read_clip = Mock(side_effect=AssertionError('real clipboard is out of scope'))
        cls.read_source = Mock(return_value='模拟消息')
        cls.controller = Controller(cls.window,LocalSource(),CaptureService(cls.read_source),
                                    cls.store.folder,clipboard_reader=cls.read_clip)
        cls.tray = cls.controller.tray
        cls.addClassCleanup(cls.tray.menu.deleteLater)

    def setUp(self):
        super().setUp()
        self.enterContext(patch.object(self.window,'raise_'))
        self.enterContext(patch.object(self.window,'activateWindow'))
        self.enterContext(patch.object(QApplication,'quit'))
        self.tray.switch.setEnabled(True)
        self.tray.switch.setChecked(True)
        self.controller.toggle(True)
        self.window.dock.tab.setWindowOpacity(0)
        self.js("q.value='';el('#toast').hidden=true;")
        self.open_surface('floating')

    def open_surface(self,mode):
        getattr(self.tray, mode).trigger()
        for _ in range(100):
            QTest.qWait(22)
            if (self.window.dock.mode==mode and self.js(
                    "return document.body.classList.contains('library-mode')")==(mode=='library')):
                QTest.qWait(130)
                return
        self.fail("tray command did not restore " + mode)

    def test_explicit_surface_is_idempotent_and_keeps_draft(self):
        self.js("input('#quick input','本周打样安排');click('#find');input('#search input','样机')")
        self.window.close()
        self.assertTrue(self.window.closed_to_tray)
        self.open_surface('library')
        self.open_surface('library')
        self.assertFalse(self.window.closed_to_tray)
        self.assertEqual(self.js("return [q.value,search.value]"), ['本周打样安排','样机'])
        self.tray.preferences.trigger()
        QTest.qWait(170)
        self.assertTrue(self.js("return !menu.hidden && el('#transparency').type==='range'"))
        self.open_surface('floating')
        self.assertEqual(self.js("return [menu.hidden,q.value,search.value]"),[True,'本周打样安排','样机'])

    def test_pause_blocks_both_inputs_and_resume_syncs_the_panel(self):
        self.tray.pause.trigger()
        QTest.qWait(110)
        self.assertEqual(self.tray.pause.text(),'恢复收取')
        self.assertFalse(self.controller.hook.enabled)
        self.assertFalse(self.tray.paste.isEnabled())
        self.assertTrue(self.js("return el('#sjCollect').disabled"))
        self.controller.clicked(66,66)
        self.controller.collect_clipboard()
        self.read_source.assert_not_called()
        self.read_clip.assert_not_called()
        self.tray.pause.trigger()
        QTest.qWait(110)
        self.assertEqual(self.tray.pause.text(),'暂停收取')
        self.assertTrue(self.tray.paste.isEnabled())
        self.assertTrue(self.controller.hook.enabled)
        self.assertFalse(self.js("return el('#sjCollect').disabled"))
        self.tray.switch.setEnabled(False)
        self.assertFalse(self.tray.pause.isEnabled())

    def test_tray_commands_respect_modal_and_exit_guard(self):
        self.js("add(asText('报价'));click('#list article');input('#edit','尚未提交的详情')")
        self.tray.library.trigger()
        self.tray.preferences.trigger()
        QTest.qWait(240)
        self.assertEqual(self.js("return [popup.hidden,el('#edit').value,menu.hidden]"),
                         [False,'尚未提交的详情',True])
        self.assertEqual(self.window.dock.mode,'floating')
        self.js("popup.hidden=true;input('#quick input','待确认');click('#pin');click('#quitApp')")
        self.tray.library.trigger()
        QTest.qWait(210)
        self.assertTrue(self.js("return !menu.hidden && !el('#quitConfirm').hidden && q.value==='待确认'"))
        self.assertEqual(self.window.dock.mode,'floating')
