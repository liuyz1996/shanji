"""Route through real Qt pickers, using only synthetic records and temporary folders."""

from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtTest import QTest

from qa.surface import SurfaceHarness
from shanji.storage.references import LocalFile
from shanji.storage.workspace import Workspace


class ProjectRoutes(SurfaceHarness):
    def setUp(self):
        super().setUp()
        self.js("""
          projects[0]='宏达科技 / 门禁'; projects[1]='宏达科技 / 商务';
          projects[2]='青禾电器 / 商务'; projects[3]='恒大电子 / 照明';
          window.routeKeyTest=(key,opts={})=>{
            const field=el(drop.hidden?'#projectChooser .fsearch input':'#drop .fsearch input');
            field.dispatchEvent(new KeyboardEvent('keydown',{key,bubbles:true,cancelable:true,...opts}));
          };
        """)

    def test_new_levels_are_reused_and_old_ids_survive_reload(self):
        self.js("""
          sjDesktop.importText('甲');input('#drop .fsearch input','宏达 / 商务 / 样机 / 报价');
          routeKeyTest('Enter',{ctrlKey:true});
        """)
        self.wait_items(1)
        self.assertEqual(
            self.store.data["projects"][50:],
            ["宏达科技", "宏达科技 / 商务 / 样机", "宏达科技 / 商务 / 样机 / 报价"],
        )
        self.assertTrue(self.store.data["items"][0]["todo"])
        self.js("""
          sjDesktop.importText('乙');input('#drop .fsearch input','宏达科技＞商务＞样机＞测试');
          routeKeyTest('Enter');
          sjDesktop.importText('丙');input('#drop .fsearch input','宏达商务样机');
          routeKeyTest('Enter');
          sjDesktop.importText('丁');input('#drop .fsearch input','宏达 / 商务');
          routeKeyTest('Enter');
        """)
        self.wait_items(4)
        reloaded = Workspace(self.store.folder)
        try:
            saved = reloaded.data
            self.assertEqual(len(saved["projects"]), 54)
            self.assertEqual(saved["projects"][53], "宏达科技 / 商务 / 样机 / 测试")
            self.assertEqual(saved["projects"][1], "宏达科技 / 商务")
            self.assertEqual(
                {r["t"]: r["p"] for r in saved["items"]},
                {"甲": 52, "乙": 53, "丙": 51, "丁": 1},
            )
            self.assertEqual(saved["pinnedIds"], [0, 1, 2])
        finally:
            reloaded.close()

    def test_common_prefix_tab_reveals_company_without_submitting(self):
        snapshot = self.js("""
          projects[3]='宏达电子'; sjDesktop.importText('电源修改');
          for (const text of ['宏达商物','宏达 / 采购','宏达 / 商务']) {
            input('#drop .fsearch input',text);routeKeyTest('Enter');
            if (items.length || projects.length!==50) return text;
          }
          routeKeyTest('Tab');
          return [el('#drop .fsearch input').value,items.length,projects.length];
        """)
        self.assertEqual(snapshot, ["宏达科技 / 商务", 0, 50])
        self.js("routeKeyTest('Enter')")
        self.wait_items(1)
        self.assertEqual(self.store.data["items"][0]["p"], 1)

    def test_new_client_is_not_placed_under_another_company(self):
        self.js("""
          sjDesktop.importText('全新客户');input('#drop .fsearch input','宏达电子');
          routeKeyTest('Enter');
        """)
        self.wait_items(1)
        self.assertEqual(self.store.data["projects"][50:], ["宏达电子"])

    def test_project_form_can_preview_cancel_and_commit_nested_name(self):
        observed = self.js("""
          click('#pickP');click('#projectChooser [data-cmd=new]');
          input('#projectName','启明 / 门禁 / 初样');
          el('#projectName').dispatchEvent(new Event('input',{bubbles:true}));
          const hint=el('.sj-project-plan').textContent;
          click('#backPick');return [hint,projects.length];
        """)
        self.assertIn("启明 / 门禁 / 初样", observed[0])
        self.assertEqual(observed[1], 50)
        self.js("""
          click('#projectChooser [data-cmd=new]');input('#projectName','启明 / 门禁 / 初样');
          click('#okProject');
        """)
        self.assertTrue(self.flush())
        self.assertEqual(
            self.store.data["projects"][50:],
            ["启明", "启明 / 门禁", "启明 / 门禁 / 初样"],
        )
        self.assertEqual(self.store.data["project"], 52)

    def test_management_enter_is_blocked_until_customer_is_confirmed(self):
        self.assertEqual(
            self.js("""
          projects[3]='宏达电子'; click('#pickP');
          input('#projectChooser .fsearch input','宏达 / 商务');
          routeKeyTest('Enter');routeKeyTest('Tab');
          return [popup.hidden,el('#projectChooser .fsearch input').value,project];
        """),
            [False, "宏达科技 / 商务", 0],
        )
        self.js("routeKeyTest('Enter')")
        self.assertTrue(self.js("return popup.hidden && project===1"))

    def test_project_path_must_not_consume_another_parent(self):
        self.js("""
          sjDesktop.importText('第一阶段'); input('#drop .fsearch input','新户 / 商务');
          routeKeyTest('Enter'); sjDesktop.importText('另一阶段');
          input('#drop .fsearch input','宏达科技 / 研发 / 商务'); routeKeyTest('Enter');
        """)
        self.wait_items(2)
        self.assertEqual(
            self.store.data["projects"][50:],
            [
                "新户",
                "新户 / 商务",
                "宏达科技",
                "宏达科技 / 研发",
                "宏达科技 / 研发 / 商务",
            ],
        )


class DirectoryRoutes(SurfaceHarness):
    def setUp(self):
        super().setUp()
        root = Path(self.enterContext(TemporaryDirectory()))
        self.scope = root / "模拟项目"
        self.old = self.scope / "宏达科技" / "商务"
        self.old.mkdir(parents=True)
        self.original = root / "模拟测试.pdf"
        self.original.write_bytes(b"%PDF-generated")
        refs = self.store.references
        for ref in refs.roots():
            refs.forget_root(ref)
        refs.add_root(self.scope)
        self.addCleanup(self.window.collection.pool.waitForDone, 3000)
        self.js("""
          for (const id of Object.keys(sjFolderRefs)) delete sjFolderRefs[id];
          window.folderKeyTest=(key,opts={})=>el('#folderSearch').dispatchEvent(
            new KeyboardEvent('keydown',{key,bubbles:true,cancelable:true,...opts}));
        """)

    def wait_for(self, condition):
        for _ in range(160):
            if self.js("return !!(" + condition + ")"):
                return
            QTest.qWait(25)
        self.fail(condition)

    def capture(self):
        self.window.import_text(LocalFile.inspect(self.original))
        self.wait_for("el('.folder-foot button')")
        self.js("click('.folder-foot button:nth-child(2)')")
        self.wait_for("el('.folder-choice')")

    def assert_link(self, target, todo=False):
        self.wait_for("drop.hidden && !quickActive")
        self.assertTrue(self.flush())
        (row,) = self.store.data["items"]
        self.assertEqual(
            self.store.data["folderRefs"][str(row["p"])]["path"], str(target)
        )
        self.assertEqual(bool(row.get("todo")), todo)
        self.assertEqual(self.store.references.source(row["sourceRef"]), self.original)
        self.assertEqual(self.original.read_bytes(), b"%PDF-generated")
        self.assertNotIn("attachment", row)
        self.assertEqual(list(target.iterdir()), [])

    def test_mixed_pinyin_first_letters_and_typo_tab(self):
        self.capture()
        state = self.js("""
          const names=['hdsw','hongdashangwu','宏达shangwu','hongdasangwu','宏达商物'].map(q=>{
            input('#folderSearch',q);return el('.folder-choice')?.title;
          });
          const hint=el('.folder-status').textContent;
          folderKeyTest('Tab');return [names,hint,el('#folderSearch').value,items.length];
        """)
        self.assertEqual(state[0], [str(self.old)] * 5)
        self.assertIn("Tab", state[1])
        self.assertEqual(state[2:], [str(self.old), 0])
        self.js("folderKeyTest('Enter')")
        self.assert_link(self.old)

    def test_fuzzy_enter_still_creates_original_only_after_confirmation(self):
        (self.scope / "星云商务").mkdir()
        self.capture()
        self.assertEqual(
            self.js("""
          input('#folderSearch','星云商物'); const label=el('.folder-choice')?.title;
          folderKeyTest('Enter',{ctrlKey:true});
          return [label,el('#childName')?.value,items.length,sjPicker.mode()];
        """),
            [str(self.scope / "星云商务"), "星云商物", 0, 1],
        )
        self.assertFalse((self.scope / "星云商物").exists())
        self.js("click('#confirmChild')")
        self.assert_link(self.scope / "星云商物", todo=True)

    def test_typo_enter_previews_literal_child_under_unique_parent(self):
        self.capture()
        self.js("""
          input('#folderSearch','宏达商物');folderKeyTest('Enter');
        """)
        target = self.old.parent / "商物"
        self.assertEqual(self.js("return el('.folder-path').textContent"), str(target))
        self.assertFalse(target.exists())
        self.js("click('#confirmChild')")
        self.assert_link(target)

    def test_ambiguous_customer_requires_tab_and_never_creates_on_enter(self):
        (self.scope / "宏达电子").mkdir()
        self.capture()
        state = self.js("""
          input('#folderSearch','宏达 / 采购');folderKeyTest('Enter');
          if (el('#childName') || items.length) return false;
          input('#folderSearch','宏达商务');folderKeyTest('Enter');
          if (el('#childName') || items.length) return false;
          folderKeyTest('Tab');return [el('#folderSearch').value,items.length];
        """)
        self.assertEqual(state, [str(self.old), 0])
        self.js("folderKeyTest('Enter')")
        self.assert_link(self.old)

    def test_nested_path_creates_only_one_level_per_confirmation(self):
        self.capture()
        self.assertEqual(
            self.js("""
          input('#folderSearch','宏达 / 商务 / 样机 / 测试');
          folderKeyTest('Enter',{ctrlKey:true});
          return [el('#childName').value,el('.folder-path').textContent,items.length];
        """),
            ["样机", str(self.old / "样机"), 0],
        )
        self.assertFalse((self.old / "样机").exists())
        self.js("click('#confirmChild')")
        self.wait_for("el('#childName')?.value==='测试'")
        self.assertEqual(list((self.old / "样机").iterdir()), [])
        self.assertEqual(self.js("return items.length"), 0)
        self.js("click('#confirmChild')")
        self.assert_link(self.old / "样机" / "测试", todo=True)

    def test_cancel_after_intermediate_step_never_links_or_creates_remaining_levels(
        self,
    ):
        self.capture()
        self.js("""
          input('#folderSearch','宏达科技 / 商务 / 临时评审 / 交付');
          folderKeyTest('Enter');click('#confirmChild');
        """)
        self.wait_for("el('#childName')?.value==='交付'")
        self.js("click('#drop .cancel')")
        self.assertTrue(self.flush())
        self.assertEqual(list((self.old / "临时评审").iterdir()), [])
        self.assertEqual(self.original.read_bytes(), b"%PDF-generated")
        self.assertFalse(self.store.data["items"])

    def test_paths_outside_roots_and_traversal_never_offer_confirmation(self):
        self.capture()
        state = self.js("""
          for (const text of ['Q:/unknown-root/child','宏达科技 / .. / 越界']) {
            input('#folderSearch',text);folderKeyTest('Enter');
            if (items.length || el('#childName')) return false;
          }
          click('#drop .cancel');return true;
        """)
        self.assertTrue(state)
        self.assertTrue(self.flush())
        self.assertFalse(self.store.data["items"])
        self.assertEqual(list(self.old.iterdir()), [])

    def test_absolute_path_after_tab_can_preview_and_create_a_child(self):
        self.capture()
        self.js("""
          input('#folderSearch','宏达商物');folderKeyTest('Tab');
          input('#folderSearch',el('#folderSearch').value+'/后续');
          folderKeyTest('Enter');
        """)
        self.assertEqual(
            self.js("return el('.folder-path').textContent"), str(self.old / "后续")
        )
        self.assertFalse((self.old / "后续").exists())
        self.js("click('#confirmChild')")
        self.assert_link(self.old / "后续")

    def test_large_directory_index_does_not_drop_mixed_or_typo_matches(self):
        state = self.js("""
          const base='D:\\\\Test', data={roots:[{path:base}],rows:[{path:base,name:'Test'}]};
          for(let i=0;i<2499;i++){
            const name=i===1841?'宏达商务':i===211?'重庆制造':'控制板样本'+i;
            data.rows.push({id:String(i),name,path:base+'\\\\'+name});
          }
          const dir=sjSuggestions.folderDirectory(data);
          return ['hongdashangwu','宏达商物','hongdasangwu','宏达shangwu','chongqingzhizao'].map(q=>{
            const hit=sjSuggestions.folderSearch(dir,q);
            return [hit.matches[0]?.name,!!hit.fuzzy];
          });
        """)
        self.assertEqual(
            state,
            [
                ["宏达商务", False],
                ["宏达商务", True],
                ["宏达商务", True],
                ["宏达商务", False],
                ["重庆制造", False],
            ],
        )
