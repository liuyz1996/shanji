"""Exercise edge navigation and previews with only isolated generated records."""

import json
from unittest.mock import patch

from PySide6.QtCore import QRect, Qt
from PySide6.QtTest import QTest

from qa.surface import SurfaceHarness
from shanji.desktop.docking import Dock, EDGES


class PreviewParity(SurfaceHarness):
    def wait_for(self, predicate):
        for _ in range(140):
            if predicate():
                return
            QTest.qWait(25)
        self.fail(str(predicate))

    def wait_js(self, condition):
        self.wait_for(lambda: self.js("return !!(" + condition + ")"))

    def setUp(self):
        # The window and all its child tools were created transparent and
        # input-transparent. Exercise the real visibility branch without focus.
        for method in ("raise_", "activateWindow"):
            self.enterContext(patch.object(self.window, method))
        self.enterContext(patch.object(self.window, "smoke", False))
        self.peek = self.window.peek
        self.dock = self.window.dock
        self.edge = self.dock.tab
        self.peek.dismiss()
        self.dock.side = ""
        self.dock.timer.stop()
        self.edge.hide()
        self.window.show()
        super().setUp()
        self.js("""
          if (document.body.classList.contains('library-mode')) click('#hide');
          projects=['宏达科技 / 门禁','青禾电器 / 智能照明','宏达科技 / 商务','恒大 / 门锁'];
          pinnedIds=[0,1,2];usedIds=[3,1,2];syncKeys();
          items=Array.from({length:8},(_,i)=>({
            id:1+i,p:i===7?1:0,k:'text',src:'邮件',time:'10:41',
            todo:i>2&&i<7,done:i===3,t:'第'+(i+1)+'条测试'+(i>2&&i<7?'待办':'资料')
          }));
          serial=9;selectP(0);go(0);
          if (el('#sjTogglePeek').getAttribute('aria-pressed')==='false') click('#sjTogglePeek');
        """)
        self.wait_for(lambda: self.dock.mode == "floating")
        self.bounds = QRect(self.window.geometry())

    def tearDown(self):
        self.peek.dismiss()
        self.edge.hide()
        self.window.show()
        super().tearDown()

    def hover(self, selector):
        self.js(
            "el(" + json.dumps(selector) + ").dispatchEvent(new PointerEvent("
            "'pointermove',{bubbles:true,pointerType:'mouse'}))"
        )
        self.wait_for(self.peek.isVisible)

    def manager(self):
        self.js("click('#sjSwitch')")
        self.wait_js("document.body.classList.contains('library-mode') && shelf.offsetWidth >= 700")

    def fold(self, side):
        self.dock.show_tab(side)
        self.wait_for(lambda: self.edge.isVisible() and len(self.edge.buttons) == 3)
        self.assertFalse(self.window.isVisible())
        self.assertTrue(self.window.screen().availableGeometry().contains(self.edge.geometry()))

    def test_project_preview_marks_only_the_saved_file_and_folder(self):
        self.manager()
        self.js("""
          Object.assign(items[0],{k:'file',t:'对照样张.pdf',src:'文件'});
          Object.assign(items[1],{k:'file',t:'清单.xlsx',src:'文件'});
          render();
        """)
        self.hover('.sj-folder[data-project="0"]')
        folder = self.peek.folder.pixmap().toImage()
        original = self.peek.rows[0].icon.pixmap().toImage()
        sibling = self.peek.rows[1].icon.pixmap().toImage()
        self.assertNotEqual(original, sibling)
        self.peek.dismiss()
        self.js("""
          items[0].star=true;
          sjFolderStars.load([0]);render();
        """)
        self.hover('.sj-folder[data-project="0"]')
        self.assertNotEqual(folder, self.peek.folder.pixmap().toImage())
        self.assertNotEqual(original, self.peek.rows[0].icon.pixmap().toImage())
        self.assertEqual(sibling, self.peek.rows[1].icon.pixmap().toImage())
        self.assertEqual(self.peek.rows[0].accessibleDescription(), "已收藏")
        self.assertEqual(self.peek.rows[1].accessibleDescription(), "")
        self.js("sjFolderStars.load([]); render()")

    def test_project_shows_two_materials_and_two_open_tasks(self):
        self.manager()
        self.hover('.sj-folder[data-project="0"]')
        self.assertTrue(self.peek.is_project)
        self.assertEqual([row.property("entryId") for row in self.peek.rows if row.isVisible()], [1, 2, 5, 6])
        self.assertIn("3 份资料", self.peek.counts.text())
        self.assertIn("3 个未完成待办", self.peek.counts.text())
        self.assertIn("门禁", self.peek.name.text())
        self.peek.rows[0].click()
        self.wait_js("!popup.hidden && el('#edit')?.value==='第1条测试资料'")
        self.js("click('#dismiss')")
        self.hover('.sj-folder[data-project="1"]')
        self.assertEqual([row.property("entryId") for row in self.peek.rows if row.isVisible()], [8])
        self.peek.buttons["todo"].click()
        self.wait_js("project===1 && tab===1")
        self.assertFalse(self.peek.isVisible())

    def test_four_edges_follow_current_pin_and_return_after_cancel(self):
        self.js("selectP(2)")
        for side in EDGES:
            self.fold(side)
            self.assertEqual([b.property("projectId") for b in self.edge.buttons], [2, 0, 1])
            self.assertEqual(len({b.text() for b in self.edge.buttons}), 3)
            for b in self.edge.buttons:
                self.assertTrue(self.edge.rect().contains(b.geometry()))
            self.assertTrue(self.edge.rect().contains(self.edge.all_button.geometry()))
            self.edge.buttons[0].click()
            self.wait_js("project===2 && tab===0")
            self.wait_for(lambda: not self.edge.isVisible())
            self.wait_for(self.window.isVisible)
        self.fold("left")
        self.edge.buttons[1].click()
        self.wait_js("project===0 && tab===0")
        self.wait_for(self.window.isVisible)
        self.assertEqual(self.window.geometry(), self.bounds)

    def test_edge_hover_opens_preview_without_reopening_owner(self):
        self.fold("right")
        self.edge.preview(0)
        self.wait_for(self.peek.isVisible)
        self.assertFalse(self.window.isVisible())
        self.assertTrue(self.peek.buttons["all"].isVisible())
        self.assertFalse(self.peek.geometry().intersects(self.edge.geometry()))
        self.peek.buttons["todo"].click()
        self.wait_for(self.window.isVisible)
        self.wait_js("project===0 && tab===1")
        self.assertFalse(self.edge.isVisible())
        self.fold("bottom")
        self.edge.preview(0)
        self.wait_for(self.peek.isVisible)
        self.peek.buttons["all"].click()
        self.wait_js("!popup.hidden && el('#projectChooser') && popup.textContent.includes('全部项目')")

    def test_menu_fold_and_capture_cancel_from_edge(self):
        self.manager()
        self.js("click('#pin'); click('#sjFoldNow')")
        self.wait_for(lambda: self.edge.isVisible() and len(self.edge.buttons) == 3)
        self.assertEqual(self.dock.mode, "library")
        self.edge.preview(1)
        self.wait_for(self.peek.isVisible)
        self.window.import_text("独立测试文字", focus=False)
        self.wait_js("quickActive && !drop.hidden")
        self.assertFalse(self.peek.isVisible())
        self.assertFalse(self.edge.isVisible())
        self.js("sjDesktop.dismissPicker()")
        self.wait_for(lambda: self.edge.isVisible() and len(self.edge.buttons) == 3)
        self.edge.all_button.click()
        self.wait_for(self.window.isVisible)
        self.wait_js("!popup.hidden && el('#projectChooser')")
        self.assertEqual(self.dock.mode, "library")

    def test_pausing_hover_keeps_space_and_manual_eye(self):
        self.manager()
        self.js("click('#sjPeek')")
        self.wait_for(lambda: not self.dock.previews)
        self.js("""
          const row=el('#list article');
          row.dispatchEvent(new PointerEvent('pointermove',{bubbles:true,pointerType:'mouse'}));
          row.focus();
        """)
        QTest.qWait(490)
        self.assertFalse(self.peek.isVisible())
        self.wait_js("el('#list .sj-eye')?.getBoundingClientRect().width>=29")
        self.js("click('#list .sj-eye')")
        self.wait_for(self.peek.isVisible)
        self.assertTrue(self.peek.pin.isChecked())
        self.assertEqual(self.peek.active_id, 1)
        self.peek.dismiss()
        self.js("""
          const row=el('#list article[data-id="2"]');
          row.focus();row.dispatchEvent(new KeyboardEvent('keydown',
             {code:'Space',key:' ',bubbles:true,cancelable:true}));
        """)
        self.wait_for(self.peek.isVisible)
        self.assertTrue(self.peek.pin.isChecked())
        self.assertEqual(self.peek.active_id, 2)
        self.peek.buttons["open"].click()
        self.wait_js("!popup.hidden && el('#edit')?.value==='第2条测试资料'")

    def test_task_completion_and_restore_keep_task_purpose(self):
        self.js("go(1)")
        self.hover('article[data-id="5"]')
        self.assertEqual(self.peek.buttons["todo"].text(), "完成")
        self.peek.buttons["todo"].click()
        self.wait_js("items[4].done && items[4].todo")
        self.js("el('#toast').hidden=true")
        self.hover('article[data-id="5"]')
        self.assertEqual(self.peek.buttons["todo"].text(), "恢复待办")
        self.peek.buttons["todo"].click()
        self.wait_js("!items[4].done && items[4].todo")
        self.assertTrue(self.flush())
        self.assertFalse(self.store.data["items"][4]["done"])

    def test_zoom_uses_in_memory_image_and_esc_returns_to_list(self):
        self.js("""
          const image=document.createElement('canvas');image.width=180;image.height=100;
          const ctx=image.getContext('2d');ctx.fillStyle='#00796c';ctx.fillRect(0,0,180,100);
          Object.assign(items[0],{k:'img',img:image.toDataURL(),t:'测试图.png'});
          render();
        """)
        self.wait_js("el('article img.photo')?.naturalWidth>0")
        self.hover('article[data-id="1"]')
        self.assertTrue(self.peek.picture.isVisible())
        QTest.mouseClick(self.peek.picture, Qt.MouseButton.LeftButton)
        self.wait_js("!popup.hidden && el('#popup .sj-zoom img')?.naturalWidth===180")
        self.js("window.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',cancelable:true}))")
        self.wait_js("popup.hidden && !el('.sj-zoom')")
        self.assertEqual(self.window.geometry(), self.bounds)

    def test_preview_preferences_persist_without_affecting_main_window(self):
        self.js("""
          click('#pin');click('#sjPeekSettings');
          el('#hoverTime').value='420';
          el('#hoverTime').dispatchEvent(new Event('change'));
          if(el('#hoverFollows').checked) click('#hoverFollows');
          menu.hidden=true;
        """)
        self.wait_for(lambda: self.dock.preview_delay == 420 and not self.dock.preview_follow)
        self.window.bridge.previewPreferences(9300, True)
        self.assertEqual(self.dock.preview_delay, 420)
        self.assertFalse(self.dock.preview_follow)
        restored = Dock(self.window, self.store.folder)
        restored.poll.stop()
        self.assertEqual(restored.preview_delay, 420)
        self.assertFalse(restored.preview_follow)
        self.hover('article[data-id="1"]')
        pos = self.peek.pos()
        self.window.bridge.followPreview(1, False, 6, 7)
        self.assertEqual(self.peek.pos(), pos)
        self.assertEqual(self.window.geometry(), self.bounds)
        self.js(
            "el('#hoverTime').value='210';el('#hoverTime').dispatchEvent(new Event('change'));click('#hoverFollows')"
        )
        self.wait_for(lambda: self.dock.preview_follow and self.dock.preview_delay == 210)

    def test_no_pins_falls_back_to_current_and_empty_workspace_remains_reachable(self):
        self.js("pinnedIds=[];selectP(2)")
        self.dock.show_tab("right")
        self.wait_for(lambda: len(self.edge.buttons) == 1)
        self.assertEqual(self.edge.buttons[0].property("projectId"), 2)
        self.edge.buttons[0].click()
        self.wait_for(self.window.isVisible)
        self.js("items=[];history=[];projects=[];pinnedIds=[];usedIds=[];syncKeys();selectP(-1)")
        self.dock.show_tab("left")
        self.wait_for(lambda: self.edge.isVisible() and not self.edge.buttons)
        self.edge.all_button.click()
        self.wait_for(self.window.isVisible)
        self.assertTrue(self.js("return isOpen()"))

    def test_locked_card_stays_on_selected_row_and_dismisses_for_modal(self):
        self.manager()
        self.js("click('article[data-id=\"1\"] .sj-eye')")
        self.wait_for(self.peek.isVisible)
        self.assertTrue(self.peek.pin.isChecked())
        QTest.qWait(110)
        self.js("""
          el('article[data-id="2"]').dispatchEvent(new PointerEvent('pointermove',
            {bubbles:true,pointerType:'mouse'}));
        """)
        QTest.qWait(460)
        self.assertEqual(self.peek.active_id, 1)
        self.assertIn("第1条测试", self.peek.summary.text())
        self.assertEqual(self.js("return el('.sj-previewing')?.dataset.id"), "1")
        self.js("click('article[data-id=\"2\"] .sj-eye')")
        self.wait_for(lambda: self.peek.active_id == 2)
        self.assertTrue(self.peek.pin.isChecked())
        self.js("click('#pin')")
        self.wait_for(lambda: not self.peek.isVisible())
        self.assertTrue(self.js("return !menu.hidden && !el('.sj-previewing')"))

    def test_short_content_does_not_reuse_tall_preview_geometry(self):
        self.manager()
        self.hover('.sj-folder[data-project="0"]')
        tall = self.peek.height()
        bar = self.peek.tools.height()
        self.peek.dismiss()
        self.hover('article[data-id="1"]')
        self.assertLess(self.peek.height(), tall - 65)
        self.assertEqual(self.peek.tools.height(), bar)
        self.assertLessEqual(self.peek.tools.height(), 50)
        self.assertTrue(self.peek.screen().availableGeometry().contains(self.peek.geometry()))

    def test_follow_is_bounded_drag_locks_and_keeps_parent_still(self):
        from PySide6.QtCore import QEvent, QPointF
        from PySide6.QtGui import QMouseEvent

        self.hover('article[data-id="1"]')
        QTest.qWait(260)
        before = self.peek.pos()
        self.window.bridge.followPreview(999, False, 4, 8)
        self.assertEqual(self.peek.pos(), before)
        self.window.bridge.followPreview(1, False, 9999, -9999)
        delta = self.peek.pos() - before
        self.assertGreater(delta.manhattanLength(), 0)
        self.assertLessEqual(abs(delta.x()), 4)
        self.assertLessEqual(abs(delta.y()), 8)
        local = QPointF(32, 17)
        point = QPointF(self.peek.pos()) + local
        self.peek.mousePressEvent(
            QMouseEvent(QEvent.MouseButtonPress, local, point, Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        )
        self.assertTrue(self.peek.pin.isChecked())
        point -= QPointF(30, 42)
        self.peek.mouseMoveEvent(
            QMouseEvent(QEvent.MouseMove, local, point, Qt.NoButton, Qt.LeftButton, Qt.NoModifier)
        )
        self.peek.mouseReleaseEvent(
            QMouseEvent(QEvent.MouseButtonRelease, local, point, Qt.LeftButton, Qt.NoButton, Qt.NoModifier)
        )
        dragged = self.peek.pos()
        self.assertNotEqual(dragged, before)
        self.window.bridge.followPreview(1, False, -4, 8)
        self.assertEqual(self.peek.pos(), dragged)
        self.assertEqual(self.window.geometry(), self.bounds)

    def test_edge_rejects_late_results_and_hover_cancel(self):
        self.fold("right")
        previous = self.edge.ticket
        self.edge.schedule(self.edge.buttons[1])
        self.edge.cancel(self.edge.buttons[1])
        QTest.qWait(460)
        self.assertFalse(self.peek.isVisible())
        self.edge.schedule(self.edge.buttons[0])
        self.wait_for(self.peek.isVisible)
        self.assertEqual(self.peek.active_id, 0)
        self.edge.buttons[1].click()
        self.wait_for(self.window.isVisible)
        self.assertFalse(self.peek.isVisible())
        self.wait_js("project===1")
        self.fold("top")
        self.window.bridge.edgeProjects(previous, "[]")
        self.assertEqual([b.property("projectId") for b in self.edge.buttons], [1, 0, 2])
        self.assertTrue(self.edge.isVisible())
        self.edge.preview(2)
        self.wait_for(self.peek.isVisible)
        self.assertIn("这里还没有", self.peek.counts.text())
        self.assertFalse(any(r.isVisible() for r in self.peek.rows))
        self.peek.buttons["open"].click()
        self.wait_js("project===2 && tab===0")

    def test_popup_does_not_trigger_hover_and_ime_is_respected(self):
        self.js("""
          const row=el('#list article');
          row.dispatchEvent(new KeyboardEvent('keydown',{code:'Space',key:' ',isComposing:true,bubbles:true}));
          row.dispatchEvent(new KeyboardEvent('keydown',{code:'Space',key:' ',ctrlKey:true,bubbles:true}));
          click('#pin');
          row.dispatchEvent(new PointerEvent('pointermove',{bubbles:true,pointerType:'mouse'}));
        """)
        QTest.qWait(460)
        self.assertFalse(self.peek.isVisible())
        self.assertTrue(self.js("return !menu.hidden"))
        self.js("click('#sjPeekSettings')")
        self.wait_js("!el('#sjPreviewOptions').hidden")
        self.js("click('#pin')")
        self.wait_js("el('#sjPreviewOptions').hidden")
