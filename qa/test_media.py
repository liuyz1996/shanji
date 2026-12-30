"""Exercise the desktop production picker and SQLite store with synthetic offers only."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from PySide6.QtCore import QPoint, QMimeData, QUrl
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest

from qa.surface import SurfaceHarness
from shanji.app import Controller
from shanji.smoke_media import _EXERCISE
from shanji.services.capture import CaptureService
from shanji.services.clipboard import Clip, snapshot
from shanji.storage.workspace import Workspace
from shanji.windows.hook import HotClick


class DesktopMedia(SurfaceHarness):
    def setUp(self):
        super().setUp()
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.mime = QMimeData()
        self.image = QImage(200, 115, QImage.Format_RGB32)
        self.image.fill(0xff447799)
        self.mime.setImageData(self.image)
        self.reader = Mock(side_effect=lambda:snapshot(self.mime))
        self.hook = HotClick()
        self.controller = Controller(self.window, self.hook,
                                     CaptureService(lambda *_: self.fail("unexpected point import")),
                                     self.store.folder, clipboard_reader=self.reader)
        self.addCleanup(self.controller.deleteLater)
        self.enterContext(patch("shanji.app.QCursor.pos",return_value=QPoint(240,175)))
        self.assertTrue(self.flush())
        self.previous = set(self.store.files.glob("*"))

    def wait(self, expr):
        for _ in range(180):
            if self.js("return !!("+expr+")"):
                return
            QTest.qWait(20)
        self.fail("timeout: "+expr+" / "+str(self.js(
            "return [quickActive,drop.hidden,el('#drop .lead')?.textContent,el('#toast').textContent]")))

    def request(self, wait_for="el('#drop .sj-thumbnail:not(:disabled) img')?.naturalWidth"):
        self.hook.clipboard_requested.emit()
        self.wait("!drop.hidden && ("+wait_for+")")
        self.assertEqual(self.reader.call_count,1)

    def test_packaged_probe_waits_for_the_clickable_thumbnail(self):
        # Reproduce the gap between natural image size and the load handler.
        image = QImage(175, 91, QImage.Format_RGB32)
        image.fill(0xff12658b)
        self.mime.setImageData(image)
        self.request()
        try:
            self.js("el('#drop .sj-thumbnail').disabled=true")
            self.assertEqual(self.js("return ("+_EXERCISE+")"), 'waiting')
            self.assertEqual(self.js("""
              return [items.length, el('#drop .sj-shot-switch').getAttribute('aria-pressed'),
                el('#drop .fsearch input').value, !!el('#drop .sj-zoom')];
            """), [0,'false','',False])
        finally:
            self.js("sjDesktop.dismissPicker()")

    def test_image_preview_zoom_label_commit_restart_and_undo(self):
        self.request()
        self.assertEqual(self.js("""
            const i=el('.sj-thumbnail img'),s=el('.sj-dimensions');
            return [quickActive,items.length,i.naturalWidth,i.naturalHeight,
             s.textContent.includes('200 × 115'),document.activeElement===el('#drop .fsearch input')];
        """),[True,0,200,115,True,True])
        self.assertEqual(set(self.store.files.glob("*")),self.previous)
        self.assertTrue(self.js("""
          const body=el('#drop .fbody'),rows=body.querySelectorAll('.frow');
          return rows.length===6 && rows[5].getBoundingClientRect().bottom <= body.getBoundingClientRect().bottom+1
        """))
        self.js("""
            input('#drop .fsearch input','项目02');click('#drop .sj-shot-switch');
            click('#drop .sj-thumbnail')
        """)
        self.wait("el('.sj-zoom img')?.naturalWidth")
        self.js("window.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true,cancelable:true}))")
        self.assertEqual(self.js("""return [!el('.sj-zoom'),quickActive,
            el('#drop .fsearch input').value,el('.sj-media-type').textContent]"""),[True,True,'项目02','截图'])
        self.js("""
            click('#drop .sj-purpose [data-purpose="2"]');
            click('#drop [data-to="1"][data-mode="0"]');
        """)
        self.wait_items(1)
        self.assertTrue(self.flush())
        item, = self.store.data["items"]
        self.assertEqual((item["p"],item["star"],item["src"]),(1,True,'截图'))
        self.assertNotIn("img",item)
        self.assertNotIn("data:image",json.dumps(self.store.data))
        self.assertNotIn("blob:",json.dumps(self.store.data))
        path=self.store.resolve(item["attachment"])
        self.assertEqual(QImage(str(path)).size(),self.image.size())
        restored=Workspace(self.store.folder)
        try:
            self.assertEqual(restored.resolve(item["attachment"]),path)
        finally:
            restored.close()
        self.wait("el('#toast .sj-receipt-photo')?.naturalWidth")
        self.js("click('#toast button:not(.doit)')")
        self.wait_items(0)

    def test_clipboard_cancel_preserves_draft_without_writes(self):
        self.request()
        self.hook.clipboard_requested.emit()
        QTest.qWait(100)
        self.assertEqual(self.reader.call_count,1)
        self.js("click('#drop .cancel')")
        self.wait("!quickActive && drop.hidden")
        self.assertTrue(self.flush())
        self.assertFalse(self.store.data['items'])
        self.assertFalse(self.store.pending)
        self.assertEqual(set(self.store.files.glob("*")),self.previous)

    def test_file_preview_links_unchanged_original_and_does_not_persist_pixels(self):
        path=self.root/"sample.png"
        self.assertTrue(self.image.save(str(path)))
        original=path.read_bytes()
        self.mime.setUrls([QUrl.fromLocalFile(str(path))])
        self.request()
        self.wait("el('#folderSearch')")
        self.assertIn('仅关联原件',self.js("return el('#drop .lead').textContent"))
        self.js("click('#drop .sj-thumbnail')")
        self.wait("el('.sj-zoom img')?.naturalWidth")
        self.js("click('.sj-zoom')")
        self.wait("document.activeElement === el('#folderSearch')")
        self.js("click('#switchFolders');click('#drop [data-to=\"2\"][data-mode=\"0\"]')")
        self.wait_items(1)
        item,=self.store.data['items']
        self.assertNotIn('attachment',item)
        self.assertEqual(self.store.references.source(item['sourceRef']),path)
        self.assertEqual(original,path.read_bytes())
        self.assertEqual(set(self.store.files.glob("*")),self.previous)
        self.js("detail(items[0])")
        self.wait("el('.sj-detail-picture img')?.naturalWidth===200")
        self.assertNotIn('data:image',json.dumps(self.store.data))
        self.js("click('#dismiss')")
        moved = self.root/"moved.png"
        path.rename(moved)
        self.js("detail(items[0])")
        self.wait("el('.sj-detail-picture button')?.textContent==='暂无预览'")
        self.assertEqual(moved.read_bytes(),original)
        self.js("click('#dismiss')")

    def test_missing_or_oversize_stays_uncommitted(self):
        self.reader.side_effect=lambda:Clip('error','large')
        self.request("el('#importHint')")
        self.assertIn("1 MB",self.js("return el('#importHint').textContent"))
        self.assertTrue(self.js("return !!el('#chooseFile') && items.length===0"))
        self.js("click('#drop .cancel')")

    def test_failed_preview_never_shows_old_content(self):
        path=self.root/'bad.png'
        path.write_bytes(b'not an image')
        self.mime.setUrls([QUrl.fromLocalFile(str(path))])
        self.request("el('.sj-thumbnail')?.textContent==='暂无预览'")
        self.assertTrue(self.js("return !el('.sj-thumbnail img') && el('.sj-thumbnail').disabled"))
        self.js("click('#drop .cancel')")
        self.assertFalse(self.store.data['items'])

    def test_settings_pause_and_exit_suppress_clipboard_reads(self):
        self.controller.settings_visible(True)
        self.controller.collect_clipboard()
        self.controller.settings_visible(False)
        self.controller.toggle(False)
        self.controller.collect_clipboard()
        self.controller.toggle(True)
        self.controller.pause_import(True)
        self.controller.collect_clipboard()
        self.controller.pause_import(False)
        self.reader.assert_not_called()
        self.mime = QMimeData()
        self.mime.setText("测试文字")
        self.request("quickActive && selected?.t==='测试文字'")
        self.assertTrue(self.js("return !el('#drop .sj-thumbnail') && items.length===0"))
        self.js("click('#drop .cancel')")

    def test_last_cancelled_image_does_not_replace_next_text(self):
        self.request()
        self.js("click('#drop .cancel')")
        self.wait("!quickActive")
        QTest.qWait(100)
        self.window.import_text('仅文字')
        self.wait("quickActive && selected?.t==='仅文字'")
        self.assertFalse(self.js("return !!el('#drop .sj-thumbnail')"))
        self.js("click('#drop .cancel')")

    def test_pausing_pending_read_releases_shortcut_watch(self):
        self.hook.watch_picker(True)
        self.controller.capture.active = (42,QPoint(),0)
        self.controller.toggle(False)
        self.assertFalse(self.hook._watch_picker)
        self.assertIsNone(self.controller.capture.active)
        self.controller.toggle(True)
        self.request()
        self.js("click('#drop .cancel')")

    def test_photo_task_uses_short_label_and_thumbnail_preserving_source(self):
        self.request()
        self.js("""
            click('#drop .sj-shot-switch');click('#drop .sj-purpose [data-purpose="1"]');
            click('#drop [data-to="0"][data-mode="0"]');
        """)
        self.wait_items(1)
        self.assertEqual(self.js("return [project,tab]"), [0,0])
        self.js("""click('#shelf nav [data-tab="1"]')""")
        self.wait("el('#list .sj-task-thumb')?.naturalWidth===200")
        row, = self.store.data['items']
        self.assertRegex(row['t'], r"^截图 · \d\d:\d\d:\d\d$")
        self.assertTrue(row['original'].endswith('.png'))
        self.assertTrue(self.store.resolve(row['attachment']).exists())
        self.js("click('#list .sj-task-thumb')")
        self.wait("el('#titleTask')")
        self.js("click('#dismiss')")

    def test_stale_focus_repair_cannot_steal_focus_after_an_outside_click(self):
        ticket = self.window.focus_epoch
        self.window.stop_picker_focus()
        with patch.object(self.window,'_picker_has_window',return_value=True), \
             patch.object(self.window.view,'clearFocus') as clear:
            self.window._repair_picker_focus(ticket,True)
            self.window._repair_picker_focus(self.window.focus_epoch,False)
            clear.assert_not_called()
        with patch.object(self.window,'_picker_has_window',return_value=False), \
             patch.object(self.window.view,'clearFocus') as clear:
            self.window._repair_picker_focus(self.window.focus_epoch,True)
            clear.assert_not_called()

    def test_file_then_message_search_has_focus_without_a_click(self):
        path = self.root / 'synthetic.png'
        self.assertTrue(self.image.save(str(path)))
        self.mime.setUrls([QUrl.fromLocalFile(str(path))])
        self.request()
        self.wait("el('#folderSearch')")
        self.js("click('#drop .cancel')")
        self.wait("!quickActive")
        self.window.import_text('电源改成 12V')
        self.wait("quickActive && document.activeElement===el('#drop .fsearch input')")
        self.js("""
          document.activeElement.blur();
          sjDesktop.checkPickerFocus();
        """)
        self.wait("document.activeElement===el('#drop .fsearch input')")
        self.js("click('#drop .cancel')")

    def test_click_image_does_not_copy(self):
        self.request()
        self.js("click('#drop [data-cmd=none]')")
        self.wait_items(1)
        self.assertEqual(self.js("return [items[0].p,project,tab]"), [-2,0,0])
        self.js("click('#pickP');click('#projectChooser [data-cmd=none]')")
        self.wait("project===-2 && el('#list img.photo')?.naturalWidth===200")
        self.assertTrue(self.js("""
          const original=clip;
          let copied=false;
          try{
            clip=()=>{copied=true;};
            click('#list img.photo');
            return !copied && !popup.hidden && !!el('.sj-detail-picture');
          }finally{clip=original;}
        """))
        self.js("click('#dismiss')")

    def test_quick_draft_keeps_its_project_purpose_and_selection_after_interruption(self):
        self.js("""
          selectP(1);go(0);input('#quick input','青禾样机亮度待测');
          q.focus();q.setSelectionRange(1,4);
          sjDesktop.importText('请把电源改成 12V');
          click('#drop .sj-purpose [data-purpose="1"]');
          click('#drop [data-to="0"][data-mode="0"]');
        """)
        self.wait_items(1)
        self.assertEqual(self.js("""
          return [project,tab,q.value,document.activeElement===q,q.selectionStart,q.selectionEnd];
        """),[1,0,'青禾样机亮度待测',True,1,4])
        self.assertEqual((self.store.data['project'],self.store.data['tab']),(1,0))
        self.js("el('#quick').requestSubmit()")
        self.wait_items(2)
        self.assertEqual([(v['p'],v.get('todo',False)) for v in self.store.data['items']],[(1,False),(0,True)])

    def test_purpose_undo_cannot_redirect_an_unsubmitted_draft(self):
        self.js("""
          selectP(1);go(0);input('#quick input','A 的资料');q.focus();
          sjDesktop.importText('B 的消息');click('#drop [data-to="0"][data-mode="0"]');
        """)
        self.wait("!el('#toast').hidden && el('#toast .doit')")
        self.js("""
          click('#toast .doit');
          const task=el('#popup .intentrow [data-purpose="1"]');
          if(!task.checkVisibility())throw Error('Task action not visible in edit popup');
          task.click();
          if(items[0].todo)throw Error('Changed purpose before confirmation');
          click('#confirmRoute');
        """)
        self.wait("!el('#toast').hidden && items[0].todo")
        self.js("click('#toast button:not(.doit)')")
        self.assertEqual(self.js("return [project,tab,q.value,!!items[0].todo]"),[1,0,'A 的资料',False])
        self.js("el('#quick').requestSubmit()")
        self.wait_items(2)
        self.assertEqual([r['p'] for r in self.store.data['items']],[1,0])

    def test_cancel_reinstates_quick_entry_focus_without_saving(self):
        self.js("input('#quick input','草稿');q.focus();q.setSelectionRange(1,2)")
        self.request()
        self.js("click('#drop .cancel')")
        self.wait("!quickActive && document.activeElement===q")
        self.assertEqual(self.js("return [q.value,q.selectionStart,q.selectionEnd,items.length]"),
                         ['草稿',1,2,0])
        self.js("input('#quick input','')")

    def test_interrupted_favorite_draft_and_search_survive_image_confirmation(self):
        self.js("""
          selectP(1);go(2);input('#quick input','A 项目笔记');
          click('#find');input('#search input','A 项目');
        """)
        self.request()
        self.js("click('#drop [data-to=\"0\"][data-mode=\"0\"]')")
        self.wait_items(1)
        self.assertEqual(self.js("""
          return [project,tab,q.value,el('#search').hidden,search.value,items[0].p];
        """),[1,2,'A 项目笔记',False,'A 项目',0])
        self.js("click('#find');el('#quick').requestSubmit()")
        self.wait_items(2)
        self.assertEqual([(v['p'], v.get('star',False)) for v in self.store.data['items']],[(1,True),(0,False)])

    def test_prompt_only_on_explicit_paste_image(self):
        self.js("""
          const canvas=document.createElement('canvas');canvas.width=32;canvas.height=16;
          const bytes=Uint8Array.from(atob(canvas.toDataURL().split(',')[1]),c=>c.charCodeAt(0));
          const transfer=new DataTransfer();
          transfer.items.add(new File([bytes],'test.png',{type:'image/png'}));
          shelf.dispatchEvent(new ClipboardEvent('paste',{clipboardData:transfer,bubbles:true,cancelable:true}))
        """)
        self.wait("el('#drop .sj-thumbnail img')?.naturalWidth===32")
        self.assertFalse(self.js("return items.length"))
        self.js("click('#drop .cancel')")
        self.assertTrue(self.flush())
        self.assertEqual(set(self.store.files.glob("*")),self.previous)
