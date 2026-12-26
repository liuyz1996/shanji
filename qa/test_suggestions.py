"""Desktop project suggestions during IME composition and after commitment."""
from PySide6.QtTest import QTest

from qa.surface import SurfaceHarness


class Suggestions(SurfaceHarness):
    def setUp(self):
        super().setUp()
        self.js("""
          projects[0]='宏达商务';projects[1]='宏达门禁';
          sjDesktop.importText('调整为 12V');
          window.sendSearchKey=(key,extra={})=>el('#drop .fsearch input')
            .dispatchEvent(new KeyboardEvent('keydown',{key,bubbles:true,cancelable:true,...extra}));
        """)

    def test_uncommitted_pinyin_matches_without_creating_or_accepting(self):
        self.assertEqual(self.js("""
          const box=el('#drop .fsearch input');
          box.dispatchEvent(new CompositionEvent('compositionstart'));
          input('#drop .fsearch input',"h'd's'w");
          sendSearchKey('Enter',{isComposing:true});
          sendSearchKey('Tab',{keyCode:229});
          const before=[box.value,el('#drop .frow')?.dataset.pid,!!el('#drop .fcreate'),
                        projects.length,items.length];
          box.value='hdsw';box.dispatchEvent(new CompositionEvent('compositionend'));
          return before.concat(el('#drop .frow')?.dataset.pid);
        """), ["h'd's'w",'0',False,50,0,'0'])
        self.js("sendSearchKey('Enter')")
        self.wait_items(1)
        self.assertEqual(self.store.data['items'][0]['p'], 0)

    def test_modified_enter_cannot_fall_back_to_implicit_project_creation(self):
        self.assertEqual(self.js("""
          input('#drop .fsearch input','hongdashangwu');
          for (const flags of [{shiftKey:true},{altKey:true},{metaKey:true},{repeat:true}]) {
            sendSearchKey('Enter',flags);
          }
          return [!drop.hidden,projects.length,items.length,el('#drop .frow')?.dataset.pid];
        """), [True,50,0,'0'])

    def test_ime_keeps_preview_order_and_ignores_navigation_and_numbered_slots(self):
        self.assertEqual(self.js("""
          projects[2]='恒大电子';
          const box=el('#drop .fsearch input');
          const ids=()=>[...drop.querySelectorAll('.frow')].map(r=>r.dataset.pid);
          box.dispatchEvent(new CompositionEvent('compositionstart'));
          input('#drop .fsearch input',"h'd");
          const before=ids();
          sendSearchKey('ArrowDown');sendSearchKey('1',{altKey:true});sendSearchKey('Enter');
          box.value='hd';box.dispatchEvent(new CompositionEvent('compositionend'));
          return [before,ids(),items.length,projects.length];
        """), [['0','1','2'],['0','1','2'],0,50])

    def commit_ime_before_click(self):
        self.js("""
          projects[49]='远航电器';
          const field=el('#drop .fsearch input');
          field.dispatchEvent(new CompositionEvent('compositionstart'));
          input('#drop .fsearch input',"y'h");
          field.value='优化';
          field.dispatchEvent(new InputEvent('input',{isComposing:true,inputType:'insertCompositionText'}));
          field.dispatchEvent(new CompositionEvent('compositionend'));
        """)

    def test_final_ime_commit_precedes_pointerdown_on_visible_project(self):
        self.js("""click('#drop .sj-purpose [data-purpose="2"]')""")
        self.commit_ime_before_click()
        QTest.qWait(28)
        self.js("""
          const b=el('#drop [data-to="49"][data-mode="0"]');
          b.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true,button:0}));
          b.dispatchEvent(new MouseEvent('mousedown',{bubbles:true,cancelable:true,button:0}));
        """)
        QTest.qWait(180)
        self.js("""
          const b=el('#drop [data-to="49"][data-mode="0"]');
          b.dispatchEvent(new PointerEvent('pointerup',{bubbles:true,button:0}));
          b.click();
        """)
        self.wait_items(1)
        row, = self.store.data['items']
        self.assertEqual((row['p'],row['star']),(49,True))

    def test_composition_can_end_after_mouse_down_before_click(self):
        self.assertTrue(self.js("""
          click('#drop .sj-purpose [data-purpose="1"]');
          projects[49]='远航电器';
          const field=el('#drop .fsearch input');
          field.dispatchEvent(new CompositionEvent('compositionstart'));
          input('#drop .fsearch input',"y'h");
          const b=el('#drop [data-to="49"][data-mode="0"]');
          b.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true,button:0}));
          field.value='优化';
          field.dispatchEvent(new CompositionEvent('compositionend'));
          field.dispatchEvent(new InputEvent('input',{inputType:'insertText'}));
          const kept=b.isConnected;
          b.dispatchEvent(new PointerEvent('pointerup',{bubbles:true,button:0}));
          b.click();
          return kept;
        """))
        self.wait_items(1)
        row, = self.store.data['items']
        self.assertEqual((row['p'],row['todo']),(49,True))

    def test_ime_commit_without_click_refreshes_and_keyboard_uses_new_value(self):
        self.commit_ime_before_click()
        QTest.qWait(220)
        self.assertEqual(self.js("""
          return [!!el('#drop [data-to="49"]'),!!el('#drop .fcreate'),items.length];
        """), [False,True,0])
        self.commit_ime_before_click()
        self.js("sendSearchKey('Enter')")
        self.wait_items(1)
        self.assertEqual(self.store.data['projects'][50:], ['优化'])
        self.assertEqual(self.store.data['items'][0]['p'],50)

    def test_suggestion_tab_then_enter(self):
        self.assertEqual(self.js("""
          input('#drop .fsearch input','宏达商物');
          const hint=el('#drop .fgtitle').textContent.includes('Tab');
          sendSearchKey('Tab');
          return [hint,el('#drop .fsearch input').value,items.length,projects.length];
        """), [True,'宏达商务',0,50])
        self.js("sendSearchKey('Enter')")
        self.wait_items(1)
        self.assertEqual(self.store.data['items'][0]['p'], 0)
        self.assertEqual(len(self.store.data['projects']), 50)

    def test_enter_with_similar_spelling_keeps_input_and_creates_once(self):
        self.js("""
          input('#drop .fsearch input','宏达商物');
          sendSearchKey('Enter',{ctrlKey:true});
        """)
        self.wait_items(1)
        item, = self.store.data['items']
        self.assertEqual(self.store.data['projects'][50:], ['宏达商物'])
        self.assertTrue(item['todo'])
        self.assertEqual(item['p'],50)

    def test_mixed_and_whole_pinyin_and_selection_by_mouse(self):
        self.assertEqual(self.js("""
          const queries=['宏达shangwu','hongdashangwu','hongdamj','宏达门jin'];
          return queries.map(q=>{
            input('#drop .fsearch input',q);
            return el('#drop .frow')?.dataset.pid;
          });
        """), ['0','0','1','1'])
        self.js("""click('#drop .sj-purpose [data-purpose="2"]');click('#drop [data-to="1"]')""")
        self.wait_items(1)
        item, = self.store.data['items']
        self.assertTrue(item['star'])
        self.assertEqual(item['p'],1)

    def test_composition_end_and_clear_do_not_leave_an_old_candidate(self):
        self.js("""
          input('#drop .fsearch input','宏达商物');
          click('#drop [data-cmd=clear]');
          input('#drop .fsearch input','模拟客户验收');sendSearchKey('Enter');
        """)
        self.wait_items(1)
        self.assertEqual(self.store.data['projects'][50:], ['模拟客户验收'])

    def test_literal_apostrophe_in_committed_project_is_preserved(self):
        self.js("""
          projects[9]="h'd's'w";
          input('#drop .fsearch input',"h'd's'w");
          sendSearchKey('Enter');
        """)
        self.wait_items(1)
        self.assertEqual(self.store.data['items'][0]['p'],9)
