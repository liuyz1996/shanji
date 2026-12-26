"""Drive the desktop menu in an isolated WebEngine window without quitting Qt."""
from unittest.mock import patch

from PySide6.QtCore import QSettings
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from qa.surface import SurfaceHarness, Watch


class AppMenu(SurfaceHarness):
    def setUp(self):
        super().setUp()
        self.js("q.value=''; paper.value=''")
        self.assertTrue(self.flush())
        self.quit = self.enterContext(patch.object(QApplication, 'quit'))
        self.warning = self.enterContext(patch.object(QMessageBox, 'warning'))
        self.enterContext(patch.object(self.window, 'raise_'))
        self.enterContext(patch.object(self.window, 'activateWindow'))
        # These fixtures intercept QApplication.quit and reuse the same window.
        self.window.cancel_exit()

    def wait_for(self, condition, reason):
        for _ in range(150):
            QTest.qWait(15)
            if condition():
                return
        self.fail(reason)

    def test_menu_controls_are_reachable(self):
        for width, height in ((336, 320), (356, 572)):
            with self.subTest(width=width):
                self.js(f"""
                  shelf.style.setProperty('--panel-w','{width}px');
                  shelf.style.setProperty('--panel-h','{height}px');
                  click('#pin');
                """)
                QTest.qWait(160)
                # Small panels may scroll vertically. A programmatic click alone
                # would pass even when a menu entry is clipped or under a grip.
                missed = self.js("""
                  const bounds = shelf.getBoundingClientRect();
                  return ['origin','mod','checkShortcut','resetpos','notes','help',
                          'transparency','resetTransparency','openLogs','quitApp']
                    .filter(id => {
                      const node = menu.querySelector('#'+id);
                      if (!node || node.disabled) return true;
                      node.scrollIntoView({block:'nearest'});
                      const r = node.getBoundingClientRect();
                      return !r.width || !r.height || r.left < bounds.left - 1 ||
                        r.top < bounds.top - 1 || r.right > bounds.right + 1 ||
                        r.bottom > bounds.bottom + 1 ||
                        !node.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));
                    });
                """)
                self.assertEqual(missed, [])
                self.js("click('#openLogs')")
                self.wait_for(lambda: self.js("return menu.hidden && !popup.hidden && !!el('#popup #logManager')"),
                              "log manager did not open")
                self.js("click('#dismiss'); click('#pin'); click('#help')")
                self.assertTrue(self.js("return !popup.hidden && menu.hidden"))
                self.js("click('#dismiss')")
        self.quit.assert_not_called()

    def test_background_preview_commit_and_reset(self):
        dock = self.window.dock
        with patch.object(dock, 'side', 'left'), patch.object(dock, 'pinned', True):
            self.window.layout_region()
            self.js("click('#pin')")
            QTest.qWait(150)
            watch = Watch()
            self.window.installEventFilter(watch)
            self.addCleanup(self.window.removeEventFilter, watch)
            original = self.js("""
              const range = el('#transparency');
              return [range.type, +range.min, +range.max, +range.value,
                      getComputedStyle(shelf).background];
            """)
            self.assertEqual(original[:4], ['range', 0, 80, 4])

            def saved():
                settings = QSettings(dock.settings.fileName(), QSettings.IniFormat)
                return settings.value('transparency', 4, type=int)

            for value in (0, 80, 35):
                alpha, background, opaque = self.js("""
                  const range = el('#transparency');
                  range.value = '%d';
                  range.dispatchEvent(new Event('input', {bubbles:true}));
                  return [+getComputedStyle(document.documentElement).getPropertyValue('--panel-alpha'),
                    getComputedStyle(shelf).background,
                    [shelf, el('#pickP'), el('#shelf nav button'), menu].every(
                      node => getComputedStyle(node).opacity === '1')];
                """ % value)
                self.assertAlmostEqual(alpha, 1 - value/100, places=3)
                self.assertNotEqual(background, original[4])
                self.assertTrue(opaque)
            self.assertEqual(saved(), 4)
            self.js("el('#transparency').dispatchEvent(new Event('change',{bubbles:true}))")
            self.wait_for(lambda: saved() == 35, "transparency setting was not saved")
            self.js("click('#resetTransparency')")
            self.wait_for(lambda: saved() == 4, "reset did not persist")
            self.assertEqual(self.js("return [+el('#transparency').value,getComputedStyle(shelf).background]"),
                             [4, original[4]])
            self.assertEqual((dock.side, dock.pinned), ('left', True))
            self.assertEqual(watch.changes, [])

    def test_quit_flushes_before_exiting(self):
        with patch.object(self.window, 'finish_exit', wraps=self.window.finish_exit) as finish:
            self.js("""
              add(asText('已提交的卡片')); el('#toast').hidden=true;
              click('#pin'); click('#quitApp');
            """)
            self.wait_for(lambda: self.quit.called, "quit did not wait for the save callback")
            self.assertIsNotNone(self.window.exit_started)
            finish.assert_called_once_with(True)
        self.quit.assert_called_once()
        self.assertEqual(self.store.data['items'][0]['t'], '已提交的卡片')
        self.warning.assert_not_called()

    def test_failed_quit_keeps_window_and_unsaved_change(self):
        with patch.object(self.store, 'save', side_effect=OSError('synthetic')), \
             patch.object(self.window, 'finish_exit', wraps=self.window.finish_exit) as finish, \
             self.assertLogs('shanji', 'WARNING'):
            self.js("paper.value='待重试'; click('#pin'); click('#quitApp')")
            self.wait_for(lambda: self.warning.called, "failed exit should warn the user")
            finish.assert_called_once_with(False)
        self.quit.assert_not_called()
        self.assertTrue(self.window.isVisible())
        self.assertEqual(self.js("return paper.value"), '待重试')
        self.assertTrue(self.flush())
        self.assertEqual(self.store.data['paper'], '待重试')

    def test_slow_final_save_stops_input_then_releases_it_on_failure(self):
        from shanji.app import Controller
        from shanji.services.capture import CaptureService
        from shanji.windows.hook import HotClick

        hook = HotClick()
        service = CaptureService(lambda x, y: '模拟选区')
        # Construct after page load so that the tray and system hook stay off.
        with patch.object(hook, 'start', side_effect=AssertionError), patch.object(service, 'request') as read:
            controller = Controller(self.window, hook, service, self.store.folder)
            try:
                self.js("""
                  window.qaRealFlush=flushWorkspace;
                  window.flushWorkspace=()=>new Promise(done=>window.qaRelease=done);
                  click('#pin');click('#quitApp');
                """)
                self.wait_for(lambda: self.js("return !!window.qaRelease"), "save never began")
                self.assertFalse(self.window.view.isEnabled())
                self.assertFalse(hook.enabled)
                hook.clicked.emit(80, 90)
                QTest.qWait(60)
                read.assert_not_called()
                self.js("window.qaRelease(false)")
                self.wait_for(lambda: self.warning.called, "failure did not restore the UI")
                self.assertTrue(self.window.view.isEnabled())
                self.assertTrue(hook.enabled)
                self.assertIsNone(self.window.exit_started)
                self.quit.assert_not_called()
            finally:
                self.js("window.flushWorkspace=window.qaRealFlush;delete window.qaRelease")
                controller.tray.deleteLater()
                controller.deleteLater()

    def test_exit_timeout_restores_input_and_rejects_stale_success(self):
        window = self.window
        original = window.exit_guard.interval()
        self.addCleanup(window.exit_guard.setInterval, original)
        self.addCleanup(window.cancel_exit)
        self.assertEqual(original, 60000)
        self.js("""
          window.qaRealFlush=flushWorkspace;
          window.qaRequests=[];
          window.flushWorkspace=()=>new Promise(done=>qaRequests.push(done));
        """)
        try:
            window.exit_guard.setInterval(250)
            window.request_restart()
            self.wait_for(lambda: self.warning.called, "timed out save kept the window locked")
            self.assertFalse(window.restart_requested)
            self.assertIsNone(window.exit_started)
            self.assertTrue(window.view.isEnabled())
            self.quit.assert_not_called()
            window.exit_guard.setInterval(original)
            window.request_exit()
            self.wait_for(lambda: self.js("return qaRequests.length===2"), "retry not received")
            self.js("qaRequests[0](true)")
            QTest.qWait(100)
            self.quit.assert_not_called()
            self.assertTrue(window.exit_guard.isActive())
            self.js("qaRequests[1](true)")
            self.wait_for(lambda: self.quit.called, "current save could not exit")
            self.quit.assert_called_once()
            self.assertFalse(window.exit_guard.isActive())
        finally:
            self.js("window.flushWorkspace=window.qaRealFlush;delete window.qaRequests")

    def test_unsubmitted_quick_text_can_be_kept_or_discarded(self):
        self.js("input('#quick input','未发送的文字'); click('#pin'); click('#quitApp')")
        self.assertTrue(self.js("return !menu.hidden && !!el('#quitConfirm')?.offsetHeight"))
        self.js("click('#keepEditing')")
        self.assertEqual(self.js("return [q.value,items.length]"), ['未发送的文字', 0])
        self.assertIsNone(self.window.exit_started)
        self.quit.assert_not_called()
        self.js("if(menu.hidden) click('#pin'); click('#quitApp'); click('#discardAndQuit')")
        self.wait_for(lambda: self.quit.called, "confirmed quit did not complete")
        self.assertEqual(self.store.data['items'], [])

    def test_overview_quit_explains_actual_destination(self):
        self.js("selectP(-1);go(0);input('#quick input','退出去向');click('#pin');click('#quitApp')")
        self.assertIn('「未分类」的资料', self.js("return el('#quitHint').textContent"))
        self.js("click('#saveAndQuit')")
        self.wait_for(lambda: self.quit.called, "not saved on exit")
        self.assertEqual([item['p'] for item in self.store.data['items']], [-2])

    def test_quick_text_can_be_saved_as_a_task_before_quitting(self):
        self.js("""
          shelf.style.setProperty('--panel-w','336px');
          shelf.style.setProperty('--panel-h','320px');
          go(1); input('#quick input','离开前收下这条待办');
          click('#pin'); click('#quitApp');
        """)
        QTest.qWait(150)
        self.assertTrue(self.js("""
          return ['#saveAndQuit','#keepEditing','#discardAndQuit'].every(selector => {
            const button = el(selector);
            button.scrollIntoView({block:'nearest'});
            const r = button.getBoundingClientRect();
            return r.width && r.height && button.contains(document.elementFromPoint(
              r.x+r.width/2,r.y+r.height/2));
          });
        """))
        self.quit.assert_not_called()
        self.js("click('#saveAndQuit')")
        self.wait_for(lambda: self.quit.called, "draft was not submitted before exit")
        item, = self.store.data['items']
        self.assertTrue(item['todo'])
        self.assertEqual(item['t'], '离开前收下这条待办')

    def test_staged_drop_survives_menu_and_external_quit_cancel(self):
        self.js("""
          zones(null);
          const data=new DataTransfer();
          data.items.add(new File(['sample'],'临时附件.txt'));
          el('#drop .lead').dispatchEvent(new DragEvent('drop',
            {dataTransfer:data,bubbles:true,cancelable:true}));
          click('#pin');click('#quitApp');
        """)
        self.assertTrue(self.js("return !menu.hidden && !el('#quitConfirm').hidden && el('#saveAndQuit').hidden"))
        self.js("click('#keepEditing')")
        with patch.object(QMessageBox, 'question', return_value=QMessageBox.No) as ask:
            self.window.request_restart()
            self.wait_for(lambda: ask.called, 'restart skipped the unfiled attachment')
        self.assertFalse(self.window.restart_requested)
        self.quit.assert_not_called()
        self.assertTrue(self.js("return !drop.hidden && selected.t==='临时附件.txt'"))
        self.js("click('#drop .sj-purpose [data-purpose=\"2\"]');click('#drop [data-to=\"1\"][data-mode=\"0\"]')")
        self.wait_items(1)
        self.assertTrue(self.store.data['items'][0]['star'])
