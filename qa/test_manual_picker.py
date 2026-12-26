"""Manual shortcut picker regressions on synthetic data and a private workspace."""
from qa.surface import SurfaceHarness


class ManualPicker(SurfaceHarness):
    def setUp(self):
        super().setUp()
        self.js("""
          // A dismissed dialog can retain controls from the previous test.
          if (popup.hidden) popup.replaceChildren();
          window.manualEnter = (node, options={}) => node.dispatchEvent(new KeyboardEvent(
            'keydown', {key:'Enter',bubbles:true,cancelable:true,...options}));
          window.manualHintVisible = () => {
            const hint=el('#importHint[role=status]');
            if (!hint || !hint.textContent.trim() || !hint.checkVisibility({
              opacityProperty:true,visibilityProperty:true})) return false;
            const r=hint.getBoundingClientRect(), panel=shelf.getBoundingClientRect();
            return r.width>0 && r.height>0 && r.top>=panel.top-1 && r.bottom<=panel.bottom+1 &&
                   r.left>=panel.left-1 && r.right<=panel.right+1;
          };
        """)

    def assert_project_draft(self):
        self.assertEqual(self.js("""
          return [el('#projectForm')?.checkVisibility()??false, el('#projectName')?.value,
                  projects.length, items.length, history.length];
        """), [True, "模拟客户验收", 50, 0, 0])
        self.assertTrue(self.flush())
        self.assertEqual(len(self.store.data["projects"]), 50)
        self.assertFalse(self.store.data["items"])

    def assert_project_only(self):
        self.assertTrue(self.flush())
        self.assertEqual(len(self.store.data["projects"]), 51)
        self.assertEqual(self.store.data["projects"][-1], "模拟客户验收")
        self.assertEqual(self.store.data["items"], [])

    def test_create_without_material_repeated_clicks_commit_once(self):
        self.js("""
          sjDesktop.importText('');
          input('#drop .fsearch input','模拟客户验收');
          const create=el('#drop [data-cmd=create]');
          for(let i=0;i<5;i++) {
            if(create.isConnected && create.checkVisibility()) create.click();
          }
        """)
        self.assert_project_draft()
        self.js("click('#okProject')")
        self.assert_project_only()

    def test_footer_new_without_material_can_cancel(self):
        self.js("""
          sjDesktop.importText('');
          input('#drop .fsearch input','模拟客户验收');
          click('#drop [data-cmd=new]');
        """)
        self.assert_project_draft()
        self.js("click('#dismiss')")
        self.assertTrue(self.flush())
        self.assertEqual(len(self.store.data["projects"]), 50)
        self.assertEqual(self.store.data["items"], [])

    def test_enter_never_creates_during_composition(self):
        before = self.js("""
          sjDesktop.importText('');
          input('#drop .fsearch input','模拟客户验收');
          const box=el('#drop .fsearch input');
          manualEnter(box,{isComposing:true});
          manualEnter(box,{keyCode:229});
          const before=[popup.hidden,projects.length,items.length];
          manualEnter(box);
          return before;
        """)
        self.assertEqual(before, [True, 50, 0])
        self.assert_project_draft()
        self.js("""
          manualEnter(el('#projectName'),{isComposing:true});
          manualEnter(el('#projectName'),{keyCode:229});
        """)
        self.assert_project_draft()
        self.js("manualEnter(el('#projectName'))")
        self.assert_project_only()

    def test_existing_project_explains_missing_content_before_typing(self):
        state = self.js("""
          sjDesktop.importText('');
          input('#drop .fsearch input','客户');
          click('#drop .sj-purpose [data-purpose="1"]');
          click('#drop [data-to="49"][data-mode="0"]');
          return [manualHintVisible(), quickActive, !drop.hidden,
                  el('#drop .fsearch input').value, projects.length,items.length,history.length];
        """)
        self.assertEqual(state, [True, True, True, "客户", 50, 0, 0])
        self.js("""
          input('#drop .lead input','按时送样');
          if(!el('#drop .sj-purpose [data-purpose="1"][aria-pressed=true]'))throw Error('Lost task choice');
          click('#drop [data-to="49"][data-mode="0"]');
        """)
        self.assertTrue(self.flush())
        row, = self.store.data["items"]
        self.assertEqual((row["p"], row["t"], row["todo"]), (49, "按时送样", True))

    def test_empty_project_choice_still_accepts_file_drop(self):
        self.assertTrue(self.js("""
          sjDesktop.importText('');
          input('#drop .fsearch input','客户');
          const target=el('#drop [data-to="49"][data-mode="0"]');
          target.click();
          return manualHintVisible() && !items.length && !history.length &&
            el('#drop .fsearch input').value==='客户';
        """))
        self.js("""
          const dt=new DataTransfer();
          dt.items.add(new File(['sample attachment'],'模拟附件.txt'));
          el('#drop [data-to="49"][data-mode="0"]').dispatchEvent(new DragEvent(
            'drop',{dataTransfer:dt,bubbles:true,cancelable:true}));
        """)
        self.assertTrue(self.flush())
        row, = self.store.data["items"]
        self.assertEqual(row["p"], 49)
        self.assertEqual(self.store.resolve(row["attachment"]).read_bytes(), b'sample attachment')

    def test_existing_material_preserves_normal_project_and_purpose(self):
        self.js("""
          sjDesktop.importText('模拟收集资料');
          input('#drop .fsearch input','模拟客户验收');
          click('#drop [data-cmd=create]');
        """)
        self.assert_project_draft()
        self.js("el('#projectPurpose').value='2';click('#okProject')")
        self.assertTrue(self.flush())
        row, = self.store.data["items"]
        self.assertEqual((row["p"], row["t"], row["star"]), (50, "模拟收集资料", True))

    def test_cancel_empty_project_restores_interrupted_task(self):
        self.js("""
          go(1);click('[data-new="0"]');
          input('#titleTask','保留任务草稿');input('#ed','本周五');
          sjDesktop.importText('');
          input('#drop .fsearch input','模拟客户验收');
          click('#drop [data-cmd=create]');
        """)
        self.assert_project_draft()
        state = self.js("""
          click('#dismiss');
          if(quickActive && !drop.hidden)click('#drop .cancel');
          return [!quickActive,el('#titleTask')?.value,el('#ed')?.value,projects.length,items.length];
        """)
        self.assertEqual(state, [True, "保留任务草稿", "本周五", 50, 0])
        self.js("click('#saveT')")
        self.assertTrue(self.flush())
        row, = self.store.data["items"]
        self.assertEqual((row["p"], row["t"], row["due"]), (0, "保留任务草稿", "本周五"))
