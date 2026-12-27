"""Folder and link acceptance tests, using only generated local fixtures."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PySide6.QtCore import QPoint
from PySide6.QtTest import QSignalSpy, QTest

from qa.surface import SurfaceHarness
from shanji.app import Controller
from shanji.services.capture import CaptureService
from shanji.storage.references import COPY_LIMIT, LocalFile
from shanji.storage.workspace import Workspace
from shanji.windows.hook import HotClick


class FileCollection(SurfaceHarness):
    def setUp(self):
        super().setUp()
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.scope = self.root / '项目'
        self.first = self.scope / '青禾门店' / '报价'
        self.second = self.scope / '北辰控制板' / '报价'
        for path in [self.first, self.second]:
            path.mkdir(parents=True)
        self.original = self.root / '测试原件.pdf'
        self.original.write_bytes(b'%PDF-synthetic')
        self.refs = self.store.references
        for key in self.refs.roots():
            self.refs.forget_root(key)
        self.js("for (const k of Object.keys(window.sjFolderRefs)) delete window.sjFolderRefs[k];el('#toast').hidden=true;")

    def tearDown(self):
        self.window.collection.pool.waitForDone(3000)
        super().tearDown()

    def wait_for(self, condition):
        for _ in range(180):
            if self.js("return " + condition):
                return
            QTest.qWait(25)
        self.fail("Timed out: " + condition)

    def capture(self, path=None, root=True):
        if root:
            self.refs.add_root(self.scope)
        self.window.import_text(LocalFile.inspect(path or self.original))
        self.wait_for("!!el('#folderSearch') && !!el('.folder-foot button')")
        self.js("click('.folder-foot button:nth-child(2)')")
        self.wait_for("!!el('.folder-foot button')")
        self.assertTrue(self.js("return document.activeElement===el('#folderSearch')"))

    def press(self, key):
        self.js("""
          el('#folderSearch').dispatchEvent(new KeyboardEvent('keydown',
            {key:%s,bubbles:true,cancelable:true}));
        """ % json.dumps(key))

    def confirm(self, selector=".folder-choice"):
        self.js("click(%s)" % json.dumps(selector))
        self.wait_for("drop.hidden && !quickActive")
        self.assertTrue(self.flush())

    def test_favorite_linked_directory_marks_only_matching_target_and_never_writes(self):
        self.capture()
        self.js("input('#folderSearch','青禾门店报价')")
        self.confirm()
        row, = self.store.data['items']
        project = row['p']
        self.assertEqual(self.store.data['folderRefs'][str(project)]['path'], str(self.first))
        self.js(f"selectP({project});go(0);click('#pickP')")
        self.js(f"""click('#projectChooser [data-folder-id="{project}"]');click('#dismiss')""")
        self.assertTrue(self.flush())
        self.assertEqual(self.store.data['folderStars'], [project])
        self.assertFalse(self.store.data['items'][0].get('star'))
        self.capture(root=False)
        self.js("input('#folderSearch','报价')")
        self.assertEqual(self.js("""
          return [...drop.querySelectorAll('.folder-choice')].filter(b=>
            b.querySelector('.sj-ticket')?.getBoundingClientRect().width>0).map(b=>b.title);
        """), [str(self.first)])
        self.js("click('#drop .cancel');sjFolderStars.load([]);render()")
        self.assertEqual(self.original.read_bytes(), b'%PDF-synthetic')
        self.assertFalse(list(self.first.iterdir()))
        self.assertFalse(list(self.second.iterdir()))

    def test_ime_initials_match_parent_and_child_without_writing(self):
        self.capture()
        values = self.js("""
          const field=el('#folderSearch');
          field.dispatchEvent(new CompositionEvent('compositionstart'));
          input('#folderSearch',"q'h'm'd'b'j");
          field.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',isComposing:true,bubbles:true}));
          const rows=[...document.querySelectorAll('.folder-choice')].map(v=>v.title);
          field.value='青禾门店报价';
          field.dispatchEvent(new CompositionEvent('compositionend'));
          const after=el('.folder-choice')?.title;
          click('#drop .cancel');
          return [rows,after];
        """)
        self.assertEqual(values, [[str(self.first)],str(self.first)])
        self.assertTrue(self.flush())
        self.assertFalse(self.store.data['items'])
        self.assertFalse(list(self.first.iterdir()))

    def test_trigger_through_controller_with_two_same_named_directories(self):
        self.refs.add_root(self.scope)
        picker = CaptureService(lambda x, y: LocalFile.inspect(self.original), timeout_ms=1500)
        controller = Controller(self.window, HotClick(), picker, self.store.folder)
        self.addCleanup(controller.deleteLater)
        ready = QSignalSpy(picker.ready)
        with patch('shanji.app.QCursor.pos', return_value=QPoint(55, 70)):
            controller.clicked(55, 70)
            self.assertTrue(ready.wait(3000))
        self.wait_for("!!el('#folderSearch') && !!el('.folder-foot button')")
        self.js("click('.folder-foot button:nth-child(2)')")
        self.wait_for("!!el('.folder-choice')")
        self.assertEqual(self.js("""
          input('#folderSearch','bj');return document.querySelectorAll('.folder-choice').length;
        """), 2)
        self.assertEqual(self.js("""
          input('#folderSearch','报价');
          return new Set([...drop.querySelectorAll('.folder-choice')].map(n=>n.title)).size;
        """), 2)
        self.press('Enter')
        self.assertTrue(self.js("return !drop.hidden && !el('.folder-choice.focused') && !items.length"))
        self.press('ArrowDown')
        target = self.js("return el('.folder-choice.focused').title")
        self.js("click('.folder-modes button:nth-child(2)')")
        self.press('Enter')
        self.wait_for("drop.hidden")
        self.assertTrue(self.flush())
        row, = self.store.data['items']
        self.assertTrue(row['todo'])
        self.assertEqual(self.store.data['folderRefs'][str(row['p'])]['path'], target)
        self.assertNotIn("attachment", row)
        self.assertEqual(self.refs.source(row['sourceRef']), self.original)
        self.assertEqual(list(Path(target).iterdir()), [])
        self.assertEqual(self.original.read_bytes(), b'%PDF-synthetic')
        reloaded = Workspace(self.store.folder)
        try:
            self.assertEqual(reloaded.references.source(row["sourceRef"]), self.original)
            self.assertEqual(reloaded.data['folderRefs'][str(row['p'])]['path'], target)
        finally:
            reloaded.close()

    def test_no_implicit_scan_and_browse(self):
        self.capture(root=False)
        self.assertTrue(self.js("return !el('.folder-choice') && !!el('.folder-results .primary')"))
        with patch.object(self.window.collection, "_choose", return_value=str(self.scope)):
            self.js("click('.folder-results .primary')")
            self.wait_for("!!el('.folder-choice')")
        self.assertEqual(len(self.refs.roots()), 1)
        self.js("click('.folder-foot button');click('.scope-line button')")
        self.wait_for("!!el('.folder-results .primary')")
        self.assertEqual(len(self.refs.roots()), 0)
        self.js("click('#drop .cancel')")
        self.assertFalse(self.store.data["items"])
        self.assertTrue(self.first.is_dir())

    def test_choose_text_source_and_keep_with_file_caption(self):
        self.js("""
          sjDesktop.importText('下周交付的说明');
          const from=el('#captureSource');
          from.value='微信'; from.dispatchEvent(new Event('change'));
          const data=new DataTransfer();
          data.items.add(new File(['A'],'随附.txt'));
          el('#drop .lead').dispatchEvent(new DragEvent('drop',{dataTransfer:data,bubbles:true,cancelable:true}));
          click('#drop [data-to="0"][data-mode="0"]');
        """)
        self.assertTrue(self.flush())
        row, = self.store.data['items']
        self.assertEqual((row['src'], row['origin'], row['captureNote']), ('微信','微信','下周交付的说明'))
        self.assertTrue(self.js("""
          origin='微信';render();click('#find');input('#search input','下周');
          return !!el('.sj-hit mark');
        """))
        self.js("origin='';go(0)")

    def test_manual_label_survives_subsequent_edits(self):
        self.js("""
          sjDesktop.importText('');input('.lead input','草');
          const from=el('#captureSource');
          from.value='文档';from.dispatchEvent(new Event('change'));
          input('.lead input','草稿修订了');
          click('#drop [data-to="0"][data-mode="0"]');
        """)
        self.assertTrue(self.flush())
        self.assertEqual(self.store.data['items'][0]['src'], '文档')

    def test_new_folder_explicit_confirmation_and_cancel(self):
        self.capture()
        self.js("input('#folderSearch','模拟电路');")
        self.press('Enter')
        self.assertFalse((self.scope/'模拟电路').exists())
        self.assertEqual(self.js("return el('#childName').value"), '模拟电路')
        self.js("click('.folder-foot button:first-child')")
        self.assertFalse((self.scope/'模拟电路').exists())
        self.press('Enter')
        self.confirm('#confirmChild')
        self.assertEqual(list((self.scope/'模拟电路').iterdir()), [])
        self.js("click('#toast button:not(.doit)')")
        self.assertTrue(self.flush())
        self.assertFalse(self.store.data['items'])
        self.assertTrue((self.scope/'模拟电路').is_dir())
        self.assertTrue(self.original.exists())

    def test_cancel_does_not_persist_unconfirmed_path(self):
        self.capture()
        self.assertFalse(self.js("return !!el('#keepSmall')"))
        key = self.js("const key=selected.sourceRef;click('#drop .cancel');return key")
        self.assertTrue(self.flush())
        QTest.qWait(100)
        self.assertNotIn(key,self.refs.pending)
        self.assertIsNone(self.refs.source(key))
        self.assertNotIn(str(self.original),self.store.initial())
        self.assertFalse(self.store.data['items'])

    def test_opt_in_text_boundary_and_missing_original(self):
        text = self.root / "边界.txt"
        text.write_bytes(b'x' * COPY_LIMIT)
        self.capture(text)
        self.assertTrue(self.js("return !el('#keepSmall').checked"))
        self.js("click('#keepSmall')")
        self.confirm()
        item, = self.store.data["items"]
        self.assertEqual(self.store.resolve(item['attachment']).stat().st_size, COPY_LIMIT)
        self.assertEqual(self.refs.source(item['sourceRef']), text)
        text.rename(self.root / "模拟移动.txt")
        text.write_bytes(b'other')
        self.assertIsNone(self.refs.source(item['sourceRef']))
        self.js("detail(items[0])")
        self.wait_for("popup.textContent.includes('已替换')")
        self.assertTrue(self.js("return !!el('[data-cmd=locate]') && el('[data-cmd=locateOriginal]').disabled"))

    def test_too_large_text_and_small_document_are_links_only(self):
        path = self.root / "超过一兆.txt"
        path.write_bytes(b'x' * (COPY_LIMIT + 1))
        self.capture(path)
        self.assertFalse(self.js("return !!el('#keepSmall')"))
        self.confirm()
        self.window.import_text(LocalFile.inspect(self.original))
        self.wait_for("!drop.hidden && !!el('.folder-choice')")
        self.confirm()
        self.assertEqual(len(self.store.data['items']), 2)
        self.assertTrue(all(v.get('sourceRef') and 'attachment' not in v for v in self.store.data['items']))

    def test_unusable_clipboard_bytes_do_not_poison_next_save(self):
        self.js("""
          const dt=new DataTransfer();
          dt.items.add(new File(['BMnot a bmp'],'损坏.bmp',{type:'image/bmp'}));
          el('#shelf').dispatchEvent(new ClipboardEvent('paste',
            {clipboardData:dt,bubbles:true,cancelable:true}));
        """)
        self.assertTrue(self.flush())
        self.assertFalse(self.store.data['items'])
        self.assertFalse(self.store.pending)
        self.js("add(asText('另一份'),0,true);render()")
        self.assertTrue(self.flush())
        self.assertEqual([v['t'] for v in self.store.data['items']], ['另一份'])

    def test_multibyte_paste_is_bounded_in_bytes(self):
        self.js("""
          const dt=new DataTransfer();
          dt.setData('text/plain','字'.repeat(333334));
          el('#shelf').dispatchEvent(new ClipboardEvent('paste',
            {clipboardData:dt,bubbles:true,cancelable:true}));
        """)
        self.assertTrue(self.flush())
        self.assertFalse(self.store.data['items'])

    def test_fallback_pick_file_and_composition_guard(self):
        self.refs.add_root(self.scope)
        self.js("sjDesktop.importText('')")
        with patch.object(self.window.collection, '_choose', return_value=str(self.original)):
            self.js("click('#chooseFile')")
            self.wait_for("!!el('#folderSearch') && !!el('.folder-foot button')")
        self.assertTrue(self.js("""
          const inputBox=el('#folderSearch');
          inputBox.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',isComposing:true,bubbles:true}));
          return !drop.hidden && !items.length && selected.t==='测试原件.pdf';
        """))
        self.js("click('#drop .cancel')")

    def test_append_preserves_mode_and_changing_source_cannot_block_other_saves(self):
        path = self.root / '时序.txt'
        path.write_text('initial',encoding='utf8')
        self.capture(path)
        self.js("""
          input('#folderSearch','北辰');click('.folder-modes button:nth-child(2)');
          click('#keepSmall');sjDesktop.importText('另一条独立文字');
        """)
        self.wait_for("!!el('.folder-choice')")
        self.assertEqual(self.js("""
          return [el('.folder-modes button[aria-pressed=true]').textContent,
                  el('#keepSmall').checked,el('#folderSearch').value];
        """), ['待办',True,'北辰'])
        path.write_text('version2 is different',encoding='utf8')
        self.confirm()
        self.js("add(asText('另一条待存资料'),0,true);render()")
        self.assertTrue(self.flush())
        self.assertEqual(len(self.store.data['items']), 3)
        link, = [v for v in self.store.data['items'] if v.get('sourceRef')]
        self.assertTrue(link['todo'] and link['copySkipped'])
        self.assertNotIn('attachment',link)

    def test_number_shortcut_cannot_silently_use_hidden_project_list(self):
        self.capture()
        self.assertEqual(self.js("""
          input('#folderSearch','报价');
          const mode=el('.folder-modes button:nth-child(2)');
          mode.click();mode.focus();
          mode.dispatchEvent(new KeyboardEvent('keydown',{
            altKey:true,code:'Digit1',key:'1',bubbles:true,cancelable:true}));
          return [items.length, drop.hidden, el('#folderSearch').value];
        """), [0,False,'报价'])
        self.js("click('#drop .cancel')")

    def test_repeated_cancel_offers_files_again(self):
        self.capture()
        self.js("click('#drop .cancel')")
        self.window.import_text(LocalFile.inspect(self.original))
        self.wait_for("!drop.hidden && !!el('.folder-choice')")
        self.assertTrue(self.js("return document.activeElement===el('#folderSearch')"))
        self.js("click('#drop .cancel')")
