"""Drive the log page over WebChannel with temporary files and no shell actions."""
import logging
import os
from pathlib import Path
import tempfile
from unittest.mock import patch

from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import QMessageBox

from qa.surface import SurfaceHarness
from shanji.desktop.tray import Tray
from shanji.diagnostics import LOG, handler_for
from shanji.services.log_archive import LogArchive


def line(event, level="INFO", op="ui-1"):
    return f"2025-01-02 12:34:56,012 {level} pid=1 MainThread:2 op={op} shanji test.py:1 f | {event}\n"


class LogManager(SurfaceHarness):
    def setUp(self):
        super().setUp()
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.current = self.root / "shanji_2025-01-02_12-34-56_000001_1.log"
        self.old = self.root / "shanji_2024-01-02_12-34-56_000002_2.log"
        self.current.write_text(line("app.start"), encoding="utf-8")
        self.old.write_text(line("capture.end status=timeout", "WARNING") +
                            line("workspace.save_failed", "ERROR", "save-42"), encoding="utf-8")
        self.controls = self.window.controls
        self.enterContext(patch.object(self.controls, "archive", LogArchive(self.root, self.current)))
        self.addCleanup(self.controls.pool.waitForDone, 3000)
        module = "shanji.desktop.menu_bridge."
        self.question = self.enterContext(patch(module+"QMessageBox.question", return_value=QMessageBox.No))
        self.file = self.enterContext(patch(module+"QFile"))
        self.opened = self.enterContext(patch(module+"QDesktopServices.openUrl", return_value=True))

    def wait(self, condition):
        for _ in range(100):
            if self.js("return " + condition):
                return
            QTest.qWait(15)
        self.fail(condition)

    def show(self):
        self.js("click('#pin'); click('#openLogs')")
        self.wait("el('#logRows').textContent.includes('app.start')")
        self.assertEqual(self.js("return el('#logSession').value"), self.current.name)

    def test_history_filter_search_and_reopen(self):
        replies = QSignalSpy(self.controls.logResult)
        self.show()
        self.js("""
          const runs=el('#logSession');
          runs.selectedIndex=1; runs.dispatchEvent(new Event('change'));
        """)
        self.wait("document.querySelectorAll('.logEntry').length===2")
        for key, expected in (("warning","WARNING"), ("error","ERROR")):
            self.js(f"click('[data-level={key}]')")
            self.wait(f"document.querySelectorAll('.logEntry').length===1 && !!el('.logLevel.{expected}')")
        self.js("click('[data-level=all]'); input('#logSearch','op=ui-1')")
        self.wait("document.querySelectorAll('.logEntry').length===1 && !!el('.logLevel.WARNING')")
        self.js("input('#logSearch','保存失败')")
        self.wait("document.querySelectorAll('.logEntry').length===1 && !!el('.logLevel.ERROR')")
        self.assertIn("save-42", self.js("return el('#logRows pre').textContent"))
        past = replies.at(replies.count()-1)
        self.js("input('#logSearch','missing'); click('#dismiss')")
        self.show()
        self.controls.logResult.emit(*past)  # Replay a late history response.
        QTest.qWait(250)
        self.assertEqual(self.js("return [el('#logSearch').value,el('.logLevel').textContent]"), ["","信息"])

    def test_pagination_and_html_is_inert(self):
        raw = '<b id="qaInjected">sample</b>'
        self.current.write_text(line("oldest") + "".join(line(f"event-{i}") for i in range(60))
                                + line("app.start " + raw), encoding="utf-8")
        self.show()
        self.js("click('.logEntry summary')")
        self.assertIn(raw, self.js("return el('.logEntry[open] pre').textContent"))
        self.assertFalse(self.js("return !!el('#qaInjected')"))
        self.js("click('.logsMore')")
        self.wait("el('#logRows').textContent.includes('oldest') && !el('.logsMore')")
        self.assertEqual(self.js("return document.querySelectorAll('.logEntry').length"), 62)

    def test_review_and_undo_survive_log_overlay(self):
        self.js("""
          shelf.style.setProperty('--panel-w','860px');shelf.style.setProperty('--panel-h','764px');
          zones(null);
          const dt=new DataTransfer();
          for(const n of ['一','二','三'])dt.items.add(new File([n],n+'.txt'));
          el('#drop .lead').dispatchEvent(new DragEvent('drop',
            {dataTransfer:dt,bubbles:true,cancelable:true}));
          click('#drop [data-cmd=new]');input('#projectName','模拟草稿');
          click('#popup summary');click('#popup .sj-remove');
        """)
        self.show()
        self.js("click('#dismiss')")
        self.wait("!shelf.inert && !el('#logManager') && !!el('#projectName')")
        self.assertEqual(self.js("""
          return [el('#projectName').value, !!el('.sj-review[open] .sj-undo'),
                  popup.querySelectorAll('.sj-entry').length];
        """), ["模拟草稿", True, 2])
        self.assertEqual(self.js("""
          click('#popup .sj-undo');click('#backPick');
          const names=queued.map(v=>v.t);
          click('#drop .cancel');return names;
        """), ["一.txt", "二.txt", "三.txt"])

    def test_native_file_drop_does_not_close_logs_or_import(self):
        from shanji.desktop.collection_bridge import offers_for
        import json
        self.show()
        path = self.root / "模拟.txt"
        path.write_text("not imported", encoding="utf8")
        packet = offers_for(self.store.references,[path])
        self.js("sjDesktop.importFiles(" + json.dumps(packet) + ")")
        self.assertTrue(self.flush())
        self.assertTrue(self.js("return !popup.hidden && !!el('#logManager') && !items.length"))
        self.assertFalse(self.store.references.pending)
        self.js("click('#dismiss')")

    def test_copy_paste_and_keyboard_stay_inside_log_view(self):
        self.show()
        outcome = self.js("""
          const search = el('#logSearch');
          const focused = document.activeElement === search && shelf.inert;
          click('.logEntry summary');
          let copied = '';
          const original = document.execCommand;
          try {
            // Never read or write the real system clipboard.
            document.execCommand = cmd => {
              if (cmd !== 'copy') throw Error('Unexpected command');
              copied = String(window.getSelection());
              return el('#logRows pre').dispatchEvent(new ClipboardEvent('copy',
                {bubbles:true,cancelable:true}));
            };
            click('.entryActions button:last-child');
          } finally {
            document.execCommand = original;
          }
          const file = new DataTransfer();
          file.items.add(new File(['synthetic'], 'sample.txt'));
          const paste = search.dispatchEvent(new ClipboardEvent('paste',
            {clipboardData:file,bubbles:true,cancelable:true}));
          const dropAllowed = search.dispatchEvent(new DragEvent('drop',
            {dataTransfer:file,bubbles:true,cancelable:true}));
          input('#logSearch','filter');
          search.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}));
          return [focused, copied.includes('app.start'), paste, dropAllowed, search.value,
                  popup.hidden, q.value, items.length, history.length];
        """)
        self.assertEqual(outcome, [True, True, False, False, '', False, '', 0, 0])
        self.js("click('#dismiss')")
        self.wait("!shelf.inert && !el('#logManager')")
        self.assertTrue(self.flush())
        self.assertEqual(self.store.data["items"], [])

    def test_related_action_uses_exact_operation_and_resets_severity(self):
        self.current.write_text(line('app.start', op='save-10') +
                                line('workspace.batch_start', op='save-1') +
                                line('workspace.save_failed', 'ERROR', 'save-1'), encoding='utf-8')
        self.show()
        self.js("click('[data-level=error]')")
        self.wait("document.querySelectorAll('.logEntry').length===1")
        self.js("click('.logEntry summary');click('.entryActions button')")
        self.wait("document.querySelectorAll('.logEntry').length===2")
        self.assertEqual(self.js("""return [el('#logSearch').value,
              el('[data-level=all]').getAttribute('aria-pressed'),
              el('#logRows').textContent.includes('save-10')]"""), ['op=save-1', 'true', False])

    def test_detail_switch_syncs_with_tray_and_refreshes(self):
        self.addCleanup(LOG.setLevel, LOG.level)
        LOG.setLevel(logging.INFO)
        handler = handler_for(self.current)
        self.addCleanup(handler.close)
        LOG.addHandler(handler)
        self.addCleanup(LOG.removeHandler, handler)
        tray = Tray(self.window, self.root, lambda _: None)  # Never shown.
        self.addCleanup(tray.deleteLater)
        self.show()
        self.js("click('#logDetail')")
        self.wait("el('#logRows').textContent.includes('detail=True')")
        self.assertTrue(tray.detail.isChecked())
        tray.detail.setChecked(False)
        self.wait("el('#logDetail').getAttribute('aria-checked')==='false' && "
                  "el('#logRows').textContent.includes('detail=False')")

    def test_initial_detail_on_can_be_disabled_for_the_session(self):
        self.addCleanup(LOG.setLevel, LOG.level)
        LOG.setLevel(logging.DEBUG)
        tray = Tray(self.window, self.root, lambda _: None)
        self.addCleanup(tray.deleteLater)
        self.show()
        self.wait("!el('#logDetail').disabled && el('#logDetail').getAttribute('aria-checked')==='true'")
        self.assertTrue(tray.detail.isChecked())
        self.js("click('#logDetail')")
        self.wait("el('#logDetail').getAttribute('aria-checked')==='false'")
        self.assertFalse(tray.detail.isChecked())
        self.js("click('#dismiss')")
        self.wait("!el('#logManager')")
        self.show()
        self.wait("!el('#logDetail').disabled && el('#logDetail').getAttribute('aria-checked')==='false'")
        tray.detail.setChecked(True)
        self.wait("el('#logDetail').getAttribute('aria-checked')==='true'")

    def test_pending_search_cannot_append_an_old_page(self):
        with self.current.open('a', encoding='utf-8') as stream:
            stream.write(line("workspace.commit") * 70)
        self.js("click('#pin');click('#openLogs')")
        self.wait("!!el('.logsMore')")
        self.js("input('#logSearch','闪记启动');click('.logsMore')")
        self.wait("document.querySelectorAll('.logEntry').length===1 && "
                  "el('.logTitle').textContent==='闪记启动'")

    def test_compact_detail_is_visible_and_escape_restores_its_row(self):
        self.current.write_text(line("app.start") + line("workspace.commit") * 12, encoding="utf-8")
        self.js("""
          shelf.style.setProperty('--panel-w','336px');
          shelf.style.setProperty('--panel-h','320px');
        """)
        self.show()
        result = self.js("""
          const list = el('#logRows'), entry = list.children[5];
          list.scrollTop = entry.offsetTop - list.firstElementChild.offsetTop - 37;
          const before = list.scrollTop;
          entry.querySelector('summary').click();
          const box = list.getBoundingClientRect(), text = entry.querySelector('pre').getBoundingClientRect();
          const visible = text.top >= box.top && text.top + 18 <= box.bottom && !!el('#backToLogs').offsetWidth;
          document.dispatchEvent(new KeyboardEvent('keydown', {key:'Escape',bubbles:true}));
          return [before>0, visible, !entry.open, !popup.hidden,
                  Math.abs(list.scrollTop-before)<2, document.activeElement===entry.querySelector('summary')];
        """)
        self.assertEqual(result, [True]*6)

    def test_log_page_preserves_task_across_close_and_shortcut(self):
        self.js("""
          shelf.style.setProperty('--panel-w','860px');
          go(1);click('#list [data-new="0"]');
          input('#titleTask','保持未提交');input('#ed','明天');
        """)
        self.show()
        self.js("click('#dismiss')")
        self.wait("!popup.hidden && el('#titleTask')?.value==='保持未提交'")
        self.show()
        self.js("sjDesktop.importText('快捷取词');click('#drop .cancel')")
        self.wait("!popup.hidden && el('#ed')?.value==='明天'")
        self.js("click('#saveT')")
        self.wait_items(1)
        self.assertEqual(self.store.data['items'][0]['t'], '保持未提交')

    def test_open_and_cleanup_are_limited_to_archive(self):
        for path in (self.current, self.old):
            os.utime(path, (1, 1))
        self.show()
        self.js("click('#openLogFolder'); click('#openLogFile'); click('#cleanOldLogs')")
        QTest.qWait(160)
        self.assertEqual([Path(c.args[0].toLocalFile()) for c in self.opened.call_args_list],
                         [self.root, self.current])
        self.question.assert_called_once()
        self.file.assert_not_called()
        self.question.return_value = QMessageBox.Yes
        self.js("click('#cleanOldLogs')")
        QTest.qWait(160)
        self.file.assert_called_once_with(str(self.old))
        self.file.return_value.moveToTrash.assert_called_once()
        self.assertTrue(self.old.is_file() and self.current.is_file())
