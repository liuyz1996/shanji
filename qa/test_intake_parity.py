"""Corrections and text/task round trips run on synthetic records only."""

from PySide6.QtTest import QTest

from qa.surface import SurfaceHarness
from shanji.storage.workspace import Workspace


class ReceiptParity(SurfaceHarness):
    def wait_for(self, expression):
        for _ in range(120):
            if self.js("return !!(" + expression + ")"):
                return
            QTest.qWait(20)
        self.fail(expression)

    def capture(self, batch=False):
        values = ["第一条消息"] + (["第二条消息"] if batch else [])
        self.js(f"putMany({values!r}.map(asText),0,0)")
        self.assertTrue(self.flush())
        self.wait_for("!el('#toast').hidden && el('#toast .doit')")

    def start_correction(self):
        self.js("click('#toast .doit')")
        self.wait_for("!popup.hidden && el('#popup #projectChooser input')")

    def test_text_keeps_latest_title_across_conversions_and_restart(self):
        self.js("""
          add(asText('要求 12V'),0,true);
          const row=items[0]; changeUse([row],1,0);
          detail(row); input('#titleTask','改成 5V'); click('#saveT');
          changeUse([row],0,0);
        """)
        self.assertEqual(self.js("return items[0].t"), "改成 5V")
        self.js("""
          detail(items[0]);input('#edit','最后 3V');click('#update');
          changeUse([items[0]],1,0);changeUse([items[0]],0,0);
          detail(items[0]);
        """)
        self.assertEqual(
            self.js("return [el('#edit').value,el('.edit-origin div').textContent]"),
            ["最后 3V", "要求 12V"],
        )
        self.assertTrue(self.flush())
        reopened = Workspace(self.store.folder)
        self.addCleanup(reopened.close)
        (row,) = reopened.data["items"]
        self.assertEqual((row["t"], row["originalText"]), ("最后 3V", "要求 12V"))
        self.assertFalse(row["todo"])

    def test_legacy_hidden_title_recovered_only_when_body_still_matches(self):
        result = self.js("""
          const old = {k:'text',t:'12V',original:'12V',savedTitle:'5V'};
          return [old,{...old,t:'3V'},{...old,k:'file'},{...old,todo:true}].map(row=>{
            sjChanges.restoreText(row);
            sjChanges.restoreText(row);
            return [row.t,row.originalText || ''];
          });
        """)
        self.assertEqual(
            result, [["5V", "12V"], ["3V", "12V"], ["12V", ""], ["12V", ""]]
        )
        self.assertEqual(
            self.js("""
          const row={k:'text',t:'3V',original:'12V',savedTitle:'5V'};
          sjChanges.restoreText(row);return row.previousTaskText;
        """),
            "5V",
        )

    def test_restored_text_can_be_edited_back_to_the_original_and_reopened(self):
        self.js("""
          add({...asText('12V'),original:'12V',savedTitle:'5V'},0,true);
          sjChanges.restoreText(items[0]);detail(items[0]);
        """)
        self.assertEqual(self.js("return el('#edit').value"), "5V")
        self.js("input('#edit','12V');click('#update')")
        self.assertTrue(self.flush())
        other = Workspace(self.store.folder)
        self.addCleanup(other.close)
        (row,) = other.data["items"]
        self.assertNotIn("savedTitle", row)
        self.assertNotIn("original", row)
        self.assertEqual(row["t"], "12V")
        self.assertEqual(
            self.js("sjChanges.restoreText(items[0]);return items[0].t"), "12V"
        )

    def test_attachment_names_are_distinct_from_the_task(self):
        values = self.js("""
          return ['file','img'].map(k=>{
            const v={k,t:'样例.'+k};asPurpose(v,1);
            v.t='请核对';asPurpose(v,0);const name=v.t;
            asPurpose(v,1);return [name,v.t];
          });
        """)
        self.assertEqual(values, [["样例.file", "请核对"], ["样例.img", "请核对"]])

    def test_cancel_button_and_escape_preserve_original_receipt(self):
        self.capture()
        for command in (
            "click('#dismiss')",
            """document.dispatchEvent(new KeyboardEvent('keydown',
             {key:'Escape',bubbles:true,cancelable:true}))""",
        ):
            self.start_correction()
            self.js("""click('#popup [data-purpose="1"]');""" + command)
            self.wait_for(
                "popup.hidden && !el('#toast').hidden && el('#toast [data-act=view-saved]')"
            )
            self.assertEqual(
                self.js(
                    "return [items.length,items[0].p,!!items[0].todo,history.length]"
                ),
                [1, 0, False, 1],
            )
        self.js("click('#toast button:not(.doit)')")
        self.assertTrue(self.flush())
        self.assertFalse(self.store.data["items"])

    def test_one_correction_applies_project_and_purpose_atomically(self):
        self.capture(True)
        self.start_correction()
        self.js("""click('#popup [data-purpose="1"]')""")
        self.assertEqual(
            self.js("return items.map(v=>[v.p,!!v.todo])"), [[0, False], [0, False]]
        )
        self.js("""click('#projectChooser [data-to="1"]')""")
        self.assertTrue(self.flush())
        self.assertEqual(
            [(v["p"], v["todo"]) for v in self.store.data["items"]],
            [(1, True), (1, True)],
        )
        self.wait_for("!el('#toast').hidden && el('#toast .doit')")
        self.js("click('#toast button:not(.doit)')")
        self.assertTrue(self.flush())
        self.assertEqual(
            [(v["p"], bool(v.get("todo"))) for v in self.store.data["items"]],
            [(0, False)] * 2,
        )

    def test_duplicate_target_does_not_partially_move_batch(self):
        self.js("add({...asText('第二条消息'),p:1,explicit:true},0,true)")
        self.capture(True)
        self.start_correction()
        self.js("""click('#projectChooser [data-to="1"]')""")
        self.assertEqual(self.js("return items.map(v=>v.p)"), [0, 0, 1])
        self.assertTrue(
            self.js("return !popup.hidden && popup.innerText.includes('已有')")
        )
        self.js("click('#dismiss')")
        self.wait_for("!el('#toast').hidden && el('#toast .doit')")
