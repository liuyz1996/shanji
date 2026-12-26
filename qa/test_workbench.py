"""Click the production WebChannel window in a private, untitled workspace."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtTest import QTest

from qa.surface import SurfaceHarness
from qa.test_usability import Usability as _Usability
from shanji.desktop.docking import Dock
from shanji.storage.references import LocalFile


class Workbench(SurfaceHarness):
    tap = _Usability.tap
    key = _Usability.key

    def wait(self, condition, message):
        for _ in range(110):
            if condition():
                return
            QTest.qWait(35)
        self.fail(message)

    def setUp(self):
        super().setUp()
        self.actions=[]
        self.window.peek.dismiss()
        self.js("""
          if(document.body.classList.contains('library-mode'))click('#hide');
          menu.hidden=true;q.value='';search.value='';
        """)
        self.wait(lambda:self.window.dock.mode=='floating','no floating window')
        self.js("click('#resetpos')")
        QTest.qWait(170)
        self.js("""
          projects=['宏达科技 / 门禁','青禾电器 / 智能照明','恒大电子 / 门锁主板',
                    '宏达科技 / 商务','恒大电子 / 商务','北辰 / 报价'];
          pinnedIds=[0,1,2];usedIds=[3,4,5];syncKeys();selectP(0);
          q.value='';go(0);search.value='';el('#toast').hidden=true;
        """)
        self.window.dock.tab.setWindowOpacity(0)
        QTest.qWait(120)

    def tearDown(self):
        self.window.peek.dismiss()
        super().tearDown()

    def test_real_buttons_switch_filter_and_shared_drafts(self):
        self.js("""
          add({...asText('图纸签字后归档'),p:0,explicit:true},0,true);
          add({...asText('周五确认接口'),p:0,explicit:true},1,true);
          render();input('#quick input','A 项目未完成');
        """)
        self.assertEqual(self.window.panel_size, QSize(410,548))
        self.assertTrue(self.js("return el('#list article').innerText.includes('图纸签字')"))
        self.tap('nav [data-tab="1"]')
        self.assertEqual(self.js('return [tab,q.value]'),[1,''])
        self.js("input('#quick input','B 任务草稿')")
        self.tap('#sjSwitch')
        self.wait(lambda:self.window.dock.mode=='library','missing large window')
        self.assertEqual(self.js("return q.value"),'B 任务草稿')
        self.assertTrue(self.js("return el('#libraryRail').contains(el('nav'))"))
        self.tap('#libraryRail .sj-folder[data-project="1"]')
        self.assertEqual(self.js('return [project,tab,q.value]'),[1,1,''])
        self.tap('#libraryRail .sj-folder[data-project="0"]')
        self.tap('nav [data-tab="0"]')
        self.assertEqual(self.js("return q.value"),'A 项目未完成')
        self.tap('#hide')
        self.assertEqual(self.js("return [document.body.classList.contains('library-mode'),q.value]"),
                         [False,'A 项目未完成'])
        self.assertEqual(self.window.panel_size,QSize(410,548))
        self.key(Qt.Key_Escape)
        self.assertTrue(self.js("return isOpen() && !quickActive && !el('#sjCollect').hidden"))
        self.tap('#sjCollect')
        self.assertEqual(self.js('return items.length'),2)

    def test_view_settings_are_independent(self):
        small=QPoint(self.window.actual_pos)
        self.tap('#sjSwitch')
        self.wait(lambda:self.window.dock.mode=='library','switch to full')
        self.tap('#sjType')
        self.tap('#panelMenu [data-reading="large"]')
        self.assertEqual(self.js("return getComputedStyle(el('#list')).fontFamily.includes('Shanji SC')"),True)
        self.assertEqual(self.js("return document.documentElement.dataset.reading"),'large')
        self.tap('#pin')
        self.tap('#hide')
        # Qt may still be delivering the release event on a software renderer.
        # Wait for both the mode and its frame, then check the exact dimensions.
        self.wait(lambda: self.window.dock.mode == 'floating' and self.window.panel_size.width() < 656,
                  'floating layout after changing text size')
        self.assertEqual(self.window.dock.mode,'floating')
        self.assertEqual(self.window.panel_size,QSize(438,584))
        self.window.dock.pos=small-QPoint(88,30)
        self.window.dock.size=QSize(375,474)
        self.window.dock.save()
        self.tap('#sjSwitch')
        self.wait(lambda: self.window.dock.mode == 'library' and self.window.panel_size.width() >= 656,
                  'library layout after saving custom floating size')
        self.assertGreaterEqual(self.window.panel_size.width(),656)
        self.tap('#hide')
        self.wait(lambda: self.window.dock.mode == 'floating' and self.window.panel_size.width() < 656,
                  'restored floating layout')
        self.assertEqual(self.window.panel_size,QSize(375,474))
        restored=Dock(self.window,self.store.folder)
        restored.poll.stop()
        self.assertEqual(restored.size,QSize(375,474))
        self.assertEqual(restored.reading,'large')
        self.assertEqual(restored.pos,small-QPoint(88,30))
        self.tap('#pin')
        self.tap('#panelMenu [data-reading="comfort"]')
        self.tap('#pin')
        self.js("click('#resetpos')")
        QTest.qWait(180)

    def test_quick_capture_preserves_search_caret_and_nonempty_quick_entry(self):
        self.js("""
          input('#quick input','不改这个草稿');click('#find');
          input('#search input','控制板BOM');search.focus();search.setSelectionRange(2,5);
        """)
        for save in (False,True):
            self.window.import_text('请确认 B 项目',QPoint(280,160))
            self.wait(lambda:self.window.importing,'no quick import')
            self.assertTrue(self.js('return el("#drop .fsearch input")===document.activeElement'))
            if save:
                self.tap('#drop [data-to="1"]')
            else:
                self.key(Qt.Key_Escape)
            self.wait(lambda:not self.window.importing,'no return')
            self.assertEqual(self.js("""
              return [document.activeElement===search,search.selectionStart,search.selectionEnd,
                      project,tab,q.value,search.value]
            """),[True,2,5,0,0,'不改这个草稿','控制板BOM'])
        self.assertTrue(self.flush())
        self.assertEqual(self.store.data['project'],0)
        self.assertEqual(self.store.data['items'][0]['p'],1)

    def test_folder_placement_does_not_create_a_second_target_sheet(self):
        self.js("add(asText('只移动一次'),2);el('#toast').hidden=true")
        self.tap('#sjSwitch')
        self.js("""
          const origin=el('#list article'),next=el('#libraryRail [data-project="1"]');
          const transfer=new DataTransfer();
          origin.dispatchEvent(new DragEvent('dragstart',{bubbles:true,dataTransfer:transfer}));
          next.dispatchEvent(new DragEvent('dragover',{bubbles:true,cancelable:true,dataTransfer:transfer}));
        """)
        self.assertEqual(self.js("return [drop.hidden,!!el('.sj-folder.sj-destination'),items.length]"),[True,True,1])
        self.js("""
          const next=el('#libraryRail [data-project="1"]');
          next.dispatchEvent(new DragEvent('drop',{bubbles:true,cancelable:true,dataTransfer:new DataTransfer()}));
        """)
        self.assertEqual(self.js('return [items[0].p,items.length,items[0].star,project]'),[1,1,True,0])
        self.tap('#toast button')
        self.assertEqual(self.js('return [items[0].p,items.length,items[0].star]'),[0,1,True])
        self.assertTrue(self.flush())

    def test_ambiguous_project_and_empty_enter_cannot_move(self):
        self.js("""
          add(asText('留在原项目'));picker(items[0]);
          window.qaChoose=key=>el('#projectChooser input').dispatchEvent(
            new KeyboardEvent('keydown',{key,bubbles:true,cancelable:true}));
          qaChoose('Enter');
        """)
        self.assertEqual(self.js("return [popup.hidden,items[0].p]"),[False,0])
        self.js("input('#projectChooser input','商务');qaChoose('Enter')")
        self.assertEqual(self.js("return [popup.hidden,items[0].p]"),[False,0])
        self.js("qaChoose('ArrowDown');qaChoose('ArrowDown');qaChoose('Enter')")
        self.assertEqual(self.js('return [popup.hidden,items[0].p]'),[True,4])

    def test_text_duplicate_alternate_mode_and_receipt(self):
        for mode in (0,0,1):
            self.window.import_text('12V 希望改为 5V',QPoint(300,160))
            self.wait(lambda:self.window.importing,'input not open')
            if mode:
                self.tap('#drop .sj-purpose [data-purpose="1"]')
            self.tap('#drop [data-to="1"]')
            self.assertTrue(self.flush())
            self.wait(lambda:not self.window.importing,'input not closed')
        self.assertEqual(self.js('return [items.length,project,items[0].todo]'),[2,0,True])
        self.wait(lambda:self.js("return !!el('#toast [data-act=view-saved]')"),'no receipt')
        self.tap('#toast [data-act="view-saved"]')
        self.assertEqual(self.js('return [project,tab]'),[1,1])

    def test_duplicate_link_preserves_distinct_same_name_files(self):
        area=Path(self.enterContext(TemporaryDirectory()))
        for part in ('A','B'):
            (area/part).mkdir()
            (area/part/'规格书.pdf').write_bytes(part.encode('ascii'))
        self.tap('#sjSwitch')
        for name in ('A','A','B'):
            value=self.store.references.offer(LocalFile.inspect(area/name/'规格书.pdf'))
            self.js("""
              const b=el('#libraryRail .sj-folder[data-project="1"]').getBoundingClientRect();
              sjDesktop.importFiles({files:[%s],x:b.left+18,y:b.top+24});
            """ % json.dumps(value))
            self.assertTrue(self.flush())
            QTest.qWait(90)
        self.assertEqual(len(self.store.data['items']),2)
        self.assertEqual({self.store.references.source(v['sourceRef']).parent.name
                          for v in self.store.data['items']},{'A','B'})
        self.assertEqual(self.js("return [project,tab,drop.hidden]"),[0,0,True])
        self.assertEqual(sorted(p.name for p in area.iterdir()),['A','B'])

    def test_detached_preview_without_recropping(self):
        self.js("""
          add(asText('预览不会打开原件'));el('#toast').hidden=true;
          el('#list article p').dispatchEvent(new PointerEvent('pointermove',{bubbles:true,pointerType:'mouse'}));
        """)
        bounds=QRect(self.window.geometry())
        peek=self.window.peek
        self.wait(peek.isVisible,'missing detached preview')
        self.assertEqual(peek.summary.text(),'预览不会打开原件')
        self.assertEqual(self.window.geometry(),bounds)
        peek.pin.click()
        self.js("el('#shelf').dispatchEvent(new PointerEvent('pointerleave'))")
        QTest.qWait(430)
        self.assertTrue(peek.isVisible())
        self.key(Qt.Key_Escape)
        self.wait(lambda:not peek.isVisible(),'Esc did not close preview')
        self.assertTrue(self.window.isVisible())
        self.assertEqual(self.window.geometry(),bounds)
        self.js("el('#list article p').dispatchEvent(new PointerEvent('pointermove',{bubbles:true,pointerType:'mouse'}))")
        self.wait(peek.isVisible,'no second preview')
        self.assertTrue(self.window.isVisible())
        with patch.object(self.window,'js'):
            self.window.request_exit()
            self.assertFalse(peek.isVisible())
            self.window.cancel_exit()


# unittest discovery must use only the tests declared in this module.
del _Usability
