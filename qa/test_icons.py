"""Desktop icon regressions using generated records and an isolated workspace."""
import base64
import json
from pathlib import Path
import threading
from unittest.mock import patch

from PySide6.QtTest import QSignalSpy, QTest

from qa.surface import SurfaceHarness
from tests.test_file_icons import shortcut


class FileIcons(SurfaceHarness):
    def test_native_icon_after_failed_database_save_and_redraw(self):
        data = shortcut(location=Path('ui/shanji.ico').resolve())
        with patch.object(self.store, 'save', side_effect=OSError('simulated')), \
                self.assertLogs('shanji', 'ERROR'):
            self.js("""
              const dt=new DataTransfer();
              const bytes=Uint8Array.from(atob('%s'), c=>c.charCodeAt(0));
              dt.items.add(new File([bytes], '示例工具.lnk'));
              dt.items.add(new File(['text'], '项目.txt'));
              ingest(dt,0,0);
              window.qaEnd=null;
              flushWorkspace().then(ok=>window.qaEnd=ok);
            """ % base64.b64encode(data).decode('ascii'))
            for _ in range(100):
                if self.js('return window.qaEnd') is False:
                    break
                QTest.qWait(20)
            else:
                self.fail("simulated failure was not reported")
            self.js("render()")
            QTest.qWait(160)
            self.assertTrue(self.js("return !!el('.attachmentIcon[data-waiting-icon]')"))
        self.assertTrue(self.flush())
        for _ in range(100):
            if self.js("return el('.attachmentIcon img')?.naturalWidth") == 64:
                break
            QTest.qWait(20)
        else:
            self.fail("shortcut was permanently cached as unavailable before commit")
        self.assertTrue(self.js("return !!el('.attachmentIcon .shortcutBadge')"))
        self.assertEqual(len(self.store.data["items"]), 2)

    def test_delayed_icon_stays_with_its_attachment_and_is_cached(self):
        # Same name and extension, distinct attachment content and PNG dimensions.
        png = self.js("""
          window.qaShortcut=(contents,projectId)=>{
            const transfer=new DataTransfer();
            transfer.items.add(new File([contents],'同名.lnk'));
            ingest(transfer,0,projectId);
          };
          return [5,9].map(n=>{
            const c=document.createElement('canvas'); c.width=c.height=n;
            c.getContext('2d').fillRect(0,0,n,n);
            return c.toDataURL().split(',')[1];
          });
        """)
        started, release = threading.Event(), threading.Event()

        def read(path):
            self.assertTrue(path.is_relative_to(self.store.files))
            if path.read_bytes() == b'first':
                started.set()
                release.wait(8)
                return base64.b64decode(png[0])
            return base64.b64decode(png[1])

        def wait(condition):
            for _ in range(100):
                if condition():
                    return
                QTest.qWait(15)
            self.fail("native icon did not arrive")

        def width():
            return self.js("return el('#list .attachmentIcon img')?.naturalWidth")

        self.assertTrue(self.window.icons.pool.waitForDone(3000))
        signals = QSignalSpy(self.window.icons.ready)
        with patch('shanji.desktop.icon_bridge.icon_png', side_effect=read) as reader:
            try:
                self.js("qaShortcut('first',0)")
                self.wait_items(1)
                wait(started.is_set)
                self.js("qaShortcut('second',1)")
                self.wait_items(2)
                wait(lambda: width() == 9)
            finally:
                release.set()
            wait(lambda: signals.count() >= 2)
            self.assertEqual(width(), 9)
            self.js("selectP(0)")
            wait(lambda: width() == 5)
            self.assertTrue(self.js("return !!el('#list .attachmentIcon .shortcutBadge')"))
            self.assertEqual(reader.call_count, 2)
        self.assertTrue(self.flush())
        self.assertNotIn('data:image', json.dumps(self.store.data))

    def test_legacy_cards_use_last_suffix_and_accessible_labels(self):
        samples = {
            '工具.v2.LnK': 'shortcut', '网页.URL': 'shortcut', '会议.DocX': 'word',
            '结算.xlsx': 'sheet', '讲稿.PPTX': 'slides', '报告.PdF': 'pdf',
            '资料.Zip': 'archive', '说明.txt': 'text', '旁白.mp3': 'audio',
            '预览.mp4': 'video', '原稿.png': 'image', '项目.pdf.exe': 'app',
            '样例.py': 'code', '无后缀': 'generic', '未知.xyz123': 'generic',
            '<b id="qaFilename">附件</b>.pdf': 'pdf',
        }
        self.js("""
          items = %s.map(t => ({id:serial++, k:'file', t, p:0, time:'12:00', src:'文件'}));
          render();
        """ % json.dumps(list(samples)))
        rows = self.js("""
          return [...list.querySelectorAll('article')].map(node => {
            const icon = node.querySelector('.attachmentIcon[role=img]');
            return [node.querySelector('.bodytext b').textContent, icon?.dataset.kind,
                    icon?.getAttribute('aria-label'), !!icon?.querySelector('.shortcutBadge')];
          });
        """)
        self.assertCountEqual([row[0] for row in rows], samples.keys())
        for name, kind, label, badge in rows:
            with self.subTest(name=name):
                self.assertEqual(kind, samples[name])
                self.assertRegex(label or '', '[一-鿿]')
                self.assertEqual(badge, kind == 'shortcut')
        self.assertFalse(self.js("""return !!el('#qaFilename, #list [data-ext="F"]')"""))

    def test_text_and_picture_previews_keep_their_own_rendering(self):
        self.js("""
          for (const src of ['微信','邮件']) add({...asText('这只是文字.lnk'),src},0,true);
          const image = document.createElement('canvas').toDataURL('image/png');
          add({k:'img',t:'缩略图.png',img:image},0,true);
          render();
        """)
        self.assertEqual(self.js("""
          return [list.querySelectorAll('article').length, list.querySelectorAll('.attachmentIcon').length,
                  list.querySelectorAll('img.photo').length, !!el('img.photo')?.naturalWidth];
        """), [3, 0, 1, True])

    def test_shortcut_fallback_does_not_persist_icon_data(self):
        self.js("""
          const transfer = new DataTransfer();
          transfer.items.add(new File(['invalid shortcut'], '模拟失效快捷方式.lnk'));
          ingest(transfer,0,0);
        """)
        self.wait_items(1)
        self.assertTrue(self.flush())
        self.assertTrue(self.js("return !!el('#list .attachmentIcon[data-kind=shortcut] .shortcutBadge')"))
        saved = self.store.data
        self.assertNotRegex(json.dumps(saved), r'(?i)data:image|<svg|"(?:file|native|attachment)?icon"')
        self.assertEqual(self.store.resolve(saved['items'][0]['attachment']).read_bytes(),
                         b'invalid shortcut')

    def test_narrow_panel_and_renamed_file_task(self):
        self.js("""
          shelf.style.setProperty('--panel-w','336px');
          shelf.style.setProperty('--panel-h','320px');
          add({k:'file',t:'工作簿'.repeat(15)+'.xlsx',sub:'模拟文件'},0,true);
          render();
        """)
        QTest.qWait(150)
        self.assertTrue(self.js("""
          const row = el('#list article'), icon = row.querySelector('.attachmentIcon');
          const r = icon.getBoundingClientRect(), b = row.getBoundingClientRect();
          const buttons = ['star','options'].map(a=>row.querySelector('[data-act="'+a+'"]'));
          return r.width >= 24 && r.height >= 24 && r.left >= b.left-1 && r.bottom <= b.bottom+1 &&
            r.right <= row.querySelector('.bodytext').getBoundingClientRect().left+1 &&
            row.scrollWidth <= row.clientWidth+1 && buttons.every(button=>{
              const rect=button.getBoundingClientRect();
              return button.contains(document.elementFromPoint(rect.x+rect.width/2,rect.y+rect.height/2));
            });
        """))
        self.js("""
          click('#list [data-act=options]'); click('#popup [data-option=todo]');
          detail(items[0]); input('#titleTask','确认归档.pdf'); click('#saveT');
          click('#list [data-act=star]'); go(2);
        """)
        self.assertEqual(self.js("return el('#list .attachmentIcon')?.dataset.kind"), 'sheet')
        self.js("click('#find');input('#search input','xlsx')")
        self.assertEqual(self.js("return el('#list .attachmentIcon')?.dataset.kind"), 'sheet')
        self.js("click('#list [data-act=check]')")
        self.assertTrue(self.flush())
        item, = self.store.data['items']
        self.assertTrue(item['done'] and item['todo'] and item['star'])
        self.assertEqual(item['t'], '确认归档.pdf')
        self.assertTrue(item['original'].endswith('.xlsx'))
