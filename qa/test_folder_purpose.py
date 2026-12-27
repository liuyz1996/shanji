"""Check one-shot Ctrl+Enter intent with real, temporary local directories."""

from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtTest import QTest

from qa.surface import SurfaceHarness
from shanji.storage.references import LocalFile


class FolderPurpose(SurfaceHarness):
    def setUp(self):
        super().setUp()
        root = Path(self.enterContext(TemporaryDirectory()))
        self.scope = root / "模拟项目"
        self.scope.mkdir()
        self.target = self.scope / "新电源设计"
        self.original = root / "测试原件.pdf"
        self.original.write_bytes(b"%PDF-synthetic")
        refs = self.store.references
        for key in refs.roots():
            refs.forget_root(key)
        refs.add_root(self.scope)
        self.js("for(const k of Object.keys(sjFolderRefs)) delete sjFolderRefs[k];")
        self.addCleanup(self.window.collection.pool.waitForDone, 3000)
        self.capture()

    def wait_for(self, expression):
        for _ in range(180):
            if self.js("return !!(" + expression + ")"):
                return
            QTest.qWait(25)
        self.fail(expression)

    def capture(self):
        self.window.import_text(LocalFile.inspect(self.original))
        self.wait_for("!drop.hidden && el('.folder-foot button')")
        self.js("click('.folder-foot button:nth-child(2)')")
        self.wait_for("el('.folder-choice')")
        self.js("input('#folderSearch','新电源设计')")

    def enter(self, field="folderSearch", flags="ctrlKey:true"):
        self.js(f"""
          el('#{field}').dispatchEvent(new KeyboardEvent('keydown',
            {{key:'Enter',bubbles:true,cancelable:true,{flags}}}));
        """)

    def check_saved(self, target, *, todo=False, star=False):
        self.wait_for("drop.hidden && !quickActive")
        self.assertTrue(self.flush())
        row, = self.store.data["items"]
        self.assertEqual(bool(row.get("todo")), todo)
        self.assertEqual(bool(row.get("star")), star)
        self.assertEqual(self.store.data["folderRefs"][str(row["p"])]["path"], str(target))
        self.assertEqual(self.store.references.source(row["sourceRef"]), self.original)
        self.assertNotIn("attachment", row)
        self.assertEqual(self.original.read_bytes(), b"%PDF-synthetic")
        self.assertEqual(list(target.iterdir()), [])

    def test_ctrl_enter_survives_creation_and_plain_confirmation(self):
        self.enter()
        self.assertFalse(self.target.exists())
        self.assertEqual(self.js("return el('.folder-path').textContent"), str(self.target))
        self.enter("childName", "")
        self.check_saved(self.target, todo=True)

    def test_ctrl_enter_override_is_visible_but_can_be_changed(self):
        self.enter()
        self.assertEqual(self.js("return sjPicker.mode()"), 1)
        self.js("click('.folder-modes [data-purpose=\"2\"]');click('#confirmChild')")
        self.check_saved(self.target, star=True)

    def test_back_restores_favorite_instead_of_leaking_override(self):
        self.js("click('.folder-modes [data-purpose=\"2\"]')")
        self.enter()
        self.assertEqual(self.js("return sjPicker.mode()"), 1)
        self.js("click('.folder-foot button:first-child')")
        self.assertEqual(self.js("return sjPicker.mode()"), 2)
        self.assertFalse(self.target.exists())
        self.enter(flags="")
        self.js("click('#confirmChild')")
        self.check_saved(self.target, star=True)

    def test_switch_to_projects_or_cancel_discards_override(self):
        self.enter()
        self.js("click('#switchFolders')")
        self.assertEqual(self.js("return sjPicker.mode()"), 0)
        self.js("click('#switchFolders')")
        self.wait_for("el('.folder-foot button')")
        self.enter()
        self.js("click('#drop .cancel')")
        self.assertTrue(self.flush())
        self.assertFalse(self.store.data["items"])
        self.assertFalse(self.target.exists())
        self.capture()
        self.assertEqual(self.js("return sjPicker.mode()"), 0)
        self.js("input('#folderSearch','模拟项目')")
        self.enter()
        self.check_saved(self.scope, todo=True)

    def test_ime_and_repeat_do_not_submit_or_change_purpose(self):
        for flags in ("ctrlKey:true,isComposing:true", "ctrlKey:true,repeat:true"):
            self.enter(flags=flags)
            self.assertFalse(self.js("return !!el('#confirmChild')"))
            self.assertEqual(self.js("return sjPicker.mode()"), 0)
        self.enter()
        for flags in ("isComposing:true", "repeat:true"):
            self.enter("childName", flags)
        self.assertFalse(self.target.exists())
        self.assertFalse(self.js("return drop.hidden"))
        self.js("click('#confirmChild')")
        self.check_saved(self.target, todo=True)
