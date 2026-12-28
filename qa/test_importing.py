"""Regression checks through the import picker's actual DOM, using synthetic files."""
import base64
import tempfile
from pathlib import Path
from time import monotonic, sleep

from PySide6.QtCore import QMimeData, QPointF, Qt, QUrl
from PySide6.QtGui import QDragEnterEvent, QDragLeaveEvent, QDragMoveEvent, QDropEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from qa.surface import SurfaceHarness


class Importing(SurfaceHarness):
    def setUp(self):
        super().setUp()
        self.js("""
            window.qaDrag = (selector, names, type='drop') => {
              const transfer = new DataTransfer();
              for (const name of names) transfer.items.add(new File(['sample:'+name], name));
              document.querySelector(selector).dispatchEvent(new DragEvent(type,
                {dataTransfer:transfer,bubbles:true,cancelable:true}));
            };
            window.qaEnter = (selector, opts={}) => document.querySelector(selector).dispatchEvent(
              new KeyboardEvent('keydown',{key:'Enter',bubbles:true,cancelable:true,...opts}));
            window.qaText = (selector, text, mime='text/plain', action='drop') => {
              const data = new DataTransfer();
              data.setData(mime, text);
              const event = action==='paste'
                ? new ClipboardEvent(action, {clipboardData:data,bubbles:true,cancelable:true})
                : new DragEvent(action, {dataTransfer:data,bubbles:true,cancelable:true});
              return document.querySelector(selector).dispatchEvent(event);
            };
        """)

    def test_mixed_drop_keeps_files_caption_text_and_link(self):
        result = self.js("""
            sjDesktop.importText('模拟备注');
            qaDrag('#drop .lead',['A.txt','B.txt']);
            qaText('#drop .lead','单独的段落');
            click('#drop .sj-purpose [data-purpose="1"]');
            qaText('#drop [data-to="1"][data-mode="0"]','https://example.test/','text/uri-list');
            return [items.length,history.length,quickActive];
        """)
        self.assertEqual(result, [4,4,False])
        self.wait_items(4)
        rows = self.store.data['items']
        self.assertTrue(all(v['p']==1 and v['todo'] for v in rows))
        self.assertCountEqual([v['k'] for v in rows], ['file','file','text','link'])
        for row in rows:
            if row['k']=='file':
                self.assertEqual(row['captureNote'], '模拟备注')
                self.assertEqual(self.store.resolve(row['attachment']).read_bytes(),
                                 ('sample:'+row['original']).encode())

    def test_second_shortcut_appends_to_batch_and_keeps_project_search(self):
        result = self.js("""
            sjDesktop.importText('附件备注');
            qaDrag('#drop .lead',['A.txt','B.txt']);
            input('#drop .fsearch input','客户');
            sjDesktop.importText('');
            sjDesktop.importText('后来选中的文字');
            const query = el('#drop .fsearch input').value;
            const names = [...drop.querySelectorAll('li')].map(li=>li.textContent);
            click('#drop .sj-purpose [data-purpose="1"]');
            click('#drop [data-to="49"][data-mode="0"]');
            return [query,names,quickActive];
        """)
        self.assertEqual(result, ['客户',['A.txt','B.txt','后来选中的文字'],False])
        self.wait_items(3)
        rows = self.store.data['items']
        self.assertTrue(all(v['p']==49 and v['todo'] for v in rows))
        self.assertEqual({v.get('original',v['t']):v.get('captureNote') for v in rows},
                         {'A.txt':'附件备注','B.txt':'附件备注','后来选中的文字':None})
        for row in rows:
            if row['k']=='file':
                self.assertEqual(self.store.resolve(row['attachment']).read_bytes(),
                                 ('sample:'+row['original']).encode())

    def test_second_shortcut_preserves_new_project_draft(self):
        result = self.js("""
            sjDesktop.importText('');
            qaDrag('#drop [data-cmd="new"]',['A.txt']);
            input('#projectName','保留名称');el('#projectPurpose').value='2';
            sjDesktop.importText('后来选中的文字');
            sjDesktop.importText('');
            const draft = [!popup.hidden,el('#projectName').value,el('#projectPurpose').value];
            click('#okProject');
            return [draft,items.length,quickActive];
        """)
        self.assertEqual(result, [[True,'保留名称','2'],2,False])
        self.wait_items(2)
        self.assertEqual(self.store.data['projects'][-1],'保留名称')
        self.assertTrue(all(v['star'] and v['p']==50 for v in self.store.data['items']))

    def test_cancel_shortcut_restores_unsubmitted_task_and_focus(self):
        result = self.js("""
            go(1); click('#list [data-new="0"]');
            input('#titleTask','待确认时间'); input('#ed','明天 10:00');
            el('#ei').value='重要'; el('#ed').focus();
            sjDesktop.importText('无关的临时文字');
            click('#drop .cancel');
            const editor = [!popup.hidden,el('#titleTask').value,el('#ed').value,
                            el('#ei').value,document.activeElement.id,items.length];
            click('#saveT');
            return editor;
        """)
        self.assertEqual(result, [True,'待确认时间','明天 10:00','重要','ed',0])
        self.wait_items(1)
        saved, = self.store.data['items']
        self.assertTrue(saved['todo'])
        self.assertEqual((saved['t'],saved['due'],saved['priority']), ('待确认时间','明天 10:00','重要'))

    def test_save_to_new_project_restores_existing_task_editor(self):
        result = self.js("""
            add(asText('开始校对'),1); detail(items[0]); input('#titleTask','校对完成稿');
            const original = el('#titleTask');
            sjDesktop.importText('独立资料'); click('#drop [data-cmd="new"]');
            input('#projectName','独立项目'); click('#okProject');
            const restored = [!quickActive,!popup.hidden,el('#titleTask')===original,el('#titleTask')?.value];
            click('#saveT');
            return restored;
        """)
        self.assertEqual(result, [True,True,True,'校对完成稿'])
        self.assertTrue(self.flush())
        self.assertEqual([(v['t'],v['p']) for v in self.store.data['items']],
                         [('独立资料',50),('校对完成稿',0)])

    def test_second_shortcut_into_empty_manual_search_retains_caption_behavior(self):
        result = self.js("""
            sjDesktop.importText(''); input('#drop .fsearch input','客户');
            sjDesktop.importText(''); sjDesktop.importText('后补的说明');
            const query = el('#drop .fsearch input').value;
            qaDrag('#drop [data-to="49"][data-mode="0"]',['A.txt']);
            return [query,items.length,items[0].captureNote];
        """)
        self.assertEqual(result, ['客户',1,'后补的说明'])
        self.wait_items(1)
        self.assertEqual(self.store.data['items'][0]['captureNote'],'后补的说明')

    def test_text_drop_then_file_preserves_explicit_text_and_new_project(self):
        result = self.js("""
            sjDesktop.importText('');
            qaText('#drop .lead','独立文字');
            qaDrag('#drop .lead',['A.txt']);
            click('#drop [data-cmd="new"]');
            input('#projectName','混合资料');el('#projectPurpose').value='2';
            qaText('#projectForm','https://example.test/','text/uri-list');
            const allowed=qaText('#projectName','名称补充','text/plain','paste');
            click('#okProject');
            return [allowed,projects[items[0].p],items.map(v=>v.t).reverse(),
                    items.every(v=>v.star && v.p===50),project,tab];
        """)
        self.assertEqual(result, [True,'混合资料',['独立文字','A.txt','https://example.test/'],True,0,0])

    def test_invalid_data_and_cancel_keep_workspace_empty(self):
        result = self.js("""
            sjDesktop.importText('原备注');
            qaDrag('#drop .lead',['A.txt']);
            click('#drop .sj-purpose [data-purpose="1"]');
            qaText('#drop [data-to="1"][data-mode="0"]','   ');
            qaText('#drop .lead','<div>忽略</div>','text/html');
            qaDrag('#drop .lead',[]);
            const before=[quickActive,drop.hidden,selected?.t,selected?.captureNote];
            click('#drop .cancel');
            return [before,quickActive,drop.hidden,isOpen(),items.length,history.length];
        """)
        self.assertEqual(result, [[True,False,'A.txt','原备注'],False,True,True,0,0])

    def test_native_text_edit_does_not_dismiss_manual_picker(self):
        result = self.js("""
            sjDesktop.importText('');
            input('#drop .lead input','临时编辑');
            const selector='#drop .lead input';
            for (const type of ['dragstart','dragenter','dragover','drop','dragend']) {
              qaText(selector,'临时','text/plain',type);
            }
            const editing=[quickActive,drop.hidden,selected?.t,items.length];
            click('#drop .cancel');
            return [editing,quickActive,items.length];
        """)
        self.assertEqual(result, [[True,False,'临时编辑',0],False,0])

    def test_native_drag_leave_clears_highlight_without_closing_an_existing_picker(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / '模拟文件.txt'
            source.write_bytes(b'sample')
            mime = QMimeData()
            mime.setUrls([QUrl.fromLocalFile(str(source))])
            for initial in ('', "sjDesktop.importText('')",
                            "sjDesktop.importText('备注');qaDrag('#drop .lead',['A.txt'])"):
                with self.subTest(initial=initial):
                    self.js(initial)
                    point = self.js("return [shelf.offsetLeft+90,shelf.offsetTop+120]")
                    args = (QPointF(*point), Qt.CopyAction, mime, Qt.LeftButton, Qt.NoModifier)
                    for event in (QDragEnterEvent(*args), QDragMoveEvent(*args)):
                        QApplication.sendEvent(self.window.view, event)
                        QTest.qWait(100)
                    self.assertEqual(self.js("""
                      return [!drop.hidden, quickActive, shelf.classList.contains('sj-destination'), items.length];
                    """), [bool(initial), bool(initial), not initial, 0])
                    QApplication.sendEvent(self.window.view, QDragLeaveEvent())
                    QTest.qWait(150)
                    state = self.js("""
                      return [drop.hidden,quickActive,selected?.t ?? '',items.length,
                              shelf.classList.contains('sj-destination')];
                    """)
                    self.assertEqual(state, [not initial,bool(initial),'A.txt' if 'qaDrag' in initial else '',0,False])
                    if initial:
                        self.js("click('#drop .cancel')")

    def test_directory_drops_skip_folders_but_keep_empty_files(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder) / '模拟目录.txt'
            directory.mkdir()
            empty = Path(folder) / '空文件.txt'
            empty.write_bytes(b'')
            sample = Path(folder) / '模拟文档.txt'
            sample.write_bytes(b'synthetic')
            self.js("sjDesktop.importText('文件备注')")
            QTest.qWait(150)
            for sources in ([directory], [directory, empty, sample]):
                # The previous warning is displayed for several seconds. Each
                # drop must produce its own notice after the worker completes.
                x, y = self.js("""
                    el('#folderWarning')?.remove();
                    const r=el('#drop [data-to="0"][data-mode="0"]').getBoundingClientRect();
                    return [r.x+r.width/2,r.y+r.height/2];
                """)
                mime = QMimeData()
                mime.setUrls([QUrl.fromLocalFile(str(f)) for f in sources])
                args = (QPointF(x,y), Qt.CopyAction, mime, Qt.LeftButton, Qt.NoModifier)
                for event in (QDragEnterEvent(*args), QDragMoveEvent(*args)):
                    QApplication.sendEvent(self.window.view, event)
                    QTest.qWait(120)
                QApplication.sendEvent(self.window.view, QDropEvent(*args))
                deadline = monotonic() + 5
                while self.window.view.batch.active is not None and monotonic() < deadline:
                    QTest.qWait(10)
                    sleep(.001)  # Let the Python metadata worker run between Qt events.
                self.assertIsNone(self.window.view.batch.active, "file checks did not complete")
                self.assertEqual(self.js("""
                    const warning=el('#folderWarning[role=status]');
                    return warning?.offsetHeight ? warning.textContent : '';
                """), '已跳过 1 项文件夹或不支持的路径')
                if len(sources)==1:
                    self.assertEqual(self.js("return [quickActive,selected?.t,items.length]"),
                                     [True,'文件备注',0])
            self.wait_items(2)
            rows = self.store.data['items']
            self.assertTrue(all(v['captureNote']=='文件备注' for v in rows))
            self.assertTrue(all('attachment' not in v for v in rows))
            self.assertEqual({v['t']:self.store.references.source(v['sourceRef']).read_bytes() for v in rows},
                             {empty.name:b'', sample.name:b'synthetic'})

    def test_explicit_new_enter_and_ordinary_search(self):
        result = self.js("""
            click('#pickP');input('#projectChooser .fsearch input','客户');
            qaEnter('#projectChooser .fsearch input');
            const match = projects[project];
            click('#pickP');click('#projectChooser [data-cmd="new"]');
            input('#projectName','客户');
            qaEnter('#projectName',{isComposing:true});
            const composing = !popup.hidden && projects.length===50;
            qaEnter('#projectName');
            const created = projects[project];
            click('#pickP');click('#projectChooser [data-cmd="new"]');
            input('#projectName','客 户');qaEnter('#projectName');
            return [match,composing,created,projects[project],projects.length,popup.hidden];
        """)
        self.assertEqual(result, ['客户交付', True, '客户', '客户', 51, True])

    def test_file_on_existing_target_keeps_manual_note(self):
        marker = '仅供模拟的 <b>备注</b>'
        result = self.js("""
            sjDesktop.importText('');input('#drop .lead input','仅供模拟的 <b>备注</b>');
            click('#drop .sj-purpose [data-purpose="1"]');
            qaDrag('#drop [data-to="2"][data-mode="0"]',['A.txt']);
            detail(items[0]);
            return [items[0].todo,items[0].p,popup.querySelector('.capture-note').textContent,
                    !!popup.querySelector('.capture-note b'),quickActive,isOpen()];
        """)
        self.assertEqual(result, [True, 2, '导入备注 · ' + marker, False, False, True])
        self.wait_items(1)
        row = self.store.data['items'][0]
        self.assertEqual(row['captureNote'], marker)
        self.assertEqual(self.store.data['history'][0]['value']['captureNote'], marker)
        self.assertEqual(self.store.resolve(row['attachment']).read_bytes(), b'sample:A.txt')

    def test_long_name_from_search_keeps_distinguishing_suffix(self):
        result = self.js("""
            const prefix='模拟项目'.repeat(6);
            projects[0]=prefix;
            sjDesktop.importText('交付清单');
            input('#drop .fsearch input',prefix+'乙');
            click('#drop [data-cmd="create"]');
            const preserved=el('#projectName').value===prefix+'乙';
            click('#okProject');
            return [preserved,items[0].p,projects[items[0].p]===prefix+'乙',project,tab];
        """)
        self.assertEqual(result, [True,50,True,0,0])

    def test_batch_preview_back_and_new_project_purpose(self):
        result = self.js("""
            sjDesktop.importText('模拟备注');
            qaDrag('#drop .lead',['A.txt','B.txt'],'dragover');
            const hovering=el('#drop .incoming-count').textContent;
            qaDrag('#drop .lead',['A.txt','B.txt']);
            qaDrag('#drop .lead',['C.txt']);
            click('#drop details summary');
            const names = [...drop.querySelectorAll('li')].map(li=>li.textContent);
            const count = el('#drop details summary').textContent;
            click('#drop [data-cmd="new"]');click('#backPick');
            const back = el('#drop details summary').textContent;
            input('#drop .fsearch input','客户');
            click('#drop [data-cmd="create"]');
            const typed=el('#projectName').value;
            el('#projectPurpose').value='2';el('#projectPurpose').dispatchEvent(new Event('change',{bubbles:true}));
            click('#okProject');
            return [hovering,count,names,back,typed,projects[items[0].p],items.every(v=>v.star),
                    quickActive,isOpen(),project,tab];
        """)
        self.assertEqual(result, ['2 个文件', '3 项 · 查看清单', ['A.txt','B.txt','C.txt'],
                                  '3 项 · 查看清单', '客户','客户', True, False, True, 0, 0])
        self.wait_items(3)
        for row in self.store.data['items']:
            self.assertEqual(row['captureNote'], '模拟备注')
            self.assertEqual(row['p'], 50)
            self.assertTrue(row['star'])
            self.assertEqual(self.store.resolve(row['attachment']).read_bytes(), ('sample:'+row['t']).encode())

    def test_drop_on_new_project_and_cancel(self):
        result = self.js("""
            sjDesktop.importText('');qaDrag('#drop [data-cmd="new"]',['X.txt','Y.txt']);
            input('#projectName','不应创建');
            el('#projectName').dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}));
            const afterCancel = [quickActive,isOpen(),popup.hidden,items.length,projects.length];
            sjDesktop.importText('');qaDrag('#drop [data-cmd="new"]',['X.txt']);
            input('#projectName','客户交付');
            el('#projectPurpose').value='1';
            qaEnter('#projectName');
            return [afterCancel,projects.length,items[0].p,items[0].todo,'captureNote' in items[0]];
        """)
        self.assertEqual(result, [[False,True,True,0,50],50,49,True,False])

    def test_back_with_text_then_drop(self):
        result = self.js("""
            sjDesktop.importText('模拟文字'); click('#drop [data-cmd="new"]');
            click('#backPick'); qaDrag('#drop [data-to="0"][data-mode="0"]',['X.txt']);
            return [items.length,items[0].t,items[0].captureNote,history.length];
        """)
        self.assertEqual(result, [1,'X.txt','模拟文字',1])

    def test_paste_screenshot_in_picker_keeps_note_and_destination(self):
        result = self.js("""
            sjDesktop.importText('截图说明');
            const png=document.createElement('canvas');
            png.width=3;png.height=2;
            const encoded=png.toDataURL('image/png').split(',')[1];
            const bytes=Uint8Array.from(atob(encoded), c=>c.charCodeAt(0));
            const transfer=new DataTransfer();
            transfer.items.add(new File([bytes],'合成截图.png',{type:'image/png'}));
            el('#drop .fsearch input').dispatchEvent(new ClipboardEvent('paste',
              {clipboardData:transfer,bubbles:true,cancelable:true}));
            const staged=[quickActive,items.length,selected?.t,drop.hidden];
            if (!quickActive || drop.hidden) return [staged];
            qaDrag('#drop .lead',['X.txt']);
            click('#drop .sj-purpose [data-purpose="2"]');
            click('#drop [data-to="2"][data-mode="0"]');
            return [staged,encoded];
        """)
        self.assertEqual(result[0], [True,0,'合成截图.png',False])
        self.wait_items(2)
        rows = self.store.data['items']
        self.assertTrue(all(v['p']==2 and v['star'] and v['captureNote']=='截图说明' for v in rows))
        screenshot = next(v for v in rows if v['k']=='img')
        self.assertEqual(self.store.resolve(screenshot['attachment']).read_bytes(), base64.b64decode(result[1]))

    def test_paste_in_text_field_and_main_panel(self):
        result = self.js("""
            sjDesktop.importText('');
            const text=new DataTransfer();text.setData('text/plain','手动输入的普通文字');
            const allowed=el('#drop .lead input').dispatchEvent(new ClipboardEvent('paste',
              {clipboardData:text,bubbles:true,cancelable:true}));
            const fieldState=[allowed,quickActive,items.length];
            click('#drop .cancel');
            const transfer=new DataTransfer();transfer.items.add(new File(['bytes'],'主面板.txt'));
            shelf.dispatchEvent(new ClipboardEvent('paste',{clipboardData:transfer,bubbles:true,cancelable:true}));
            return [fieldState,items.length,items[0].t,items[0].p];
        """)
        self.assertEqual(result, [[True,True,0],1,'主面板.txt',0])

    def test_paste_file_into_new_project_draft(self):
        result = self.js("""
            sjDesktop.importText('附件说明');click('#drop [data-cmd="new"]');
            input('#projectName','新项目草稿');el('#projectPurpose').value='1';
            const data=new DataTransfer();data.items.add(new File(['A'],'A.txt'));
            el('#projectName').dispatchEvent(new ClipboardEvent('paste',{
              clipboardData:data,bubbles:true,cancelable:true}));
            qaDrag('#projectForm',['B.txt']);
            const draft=[el('#projectName').value,el('#projectPurpose').value,items.length,
              el('#popup .import-preview summary').textContent];
            click('#okProject');
            return [draft,items.length,items.every(v=>v.captureNote==='附件说明' && v.todo && v.p===50)];
        """)
        self.assertEqual(result, [['新项目草稿','1',0,'2 项 · 查看清单'],2,True])
