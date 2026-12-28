"""Shared-key UI checks in the temporary surface harness, with no desktop hook."""
from PySide6.QtTest import QTest

from qa.surface import SurfaceHarness


class KeySettings(SurfaceHarness):
    def setUp(self):
        super().setUp()
        self.js("sjDesktop.shortcutResult('passed','Alt'); click('#pin')")
        QTest.qWait(100)
        self.js("""
          const mode=el('#captureMode');
          mode.value='double';mode.dispatchEvent(new Event('change'));
          el('#toast').hidden=true;
        """)
        self.assertTrue(self.flush())

    def emit_keys(self, expression):
        return self.js("""
          const press=(type,key='Alt',flags={})=>{
            el('#bindingProbe').dispatchEvent(new KeyboardEvent(type,{
              key, code:key+'Left', bubbles:true, cancelable:true, ...flags
            }));
          };
          const down=()=>press('keydown','Alt',{altKey:true});
          const up=()=>press('keyup');
          const tap=()=>{down();up();};
        """ + expression + """
          return [el('#bindingProbe').dataset.state, quickActive, items.length];
        """)

    def test_trial_does_not_import_or_change_binding(self):
        self.assertEqual(self.emit_keys("tap();tap();"), ["passed",False,0])
        self.assertEqual(self.emit_keys("""
          down();press('keydown','c',{altKey:true});press('keyup','c');up();
        """), ["idle",False,0])
        self.assertEqual(self.emit_keys("""
          down();
          el('#bindingProbe').dispatchEvent(new PointerEvent('pointerdown',{
            bubbles:true,cancelable:true,button:0,buttons:1,altKey:true
          }));
          up();
        """), ["idle",False,0])
        self.assertEqual(self.emit_keys("""
          down();
          el('#bindingProbe').dispatchEvent(new PointerEvent('pointerdown',{
            bubbles:true,cancelable:true,button:2,buttons:2,altKey:true
          }));
          up();
        """), ["passed",False,0])
        self.assertEqual(self.js("return [mod,window.sjCaptureMode]"), ["Alt","double"])

    def test_empty_home_teaches_active_shortcut_and_opens_help(self):
        self.js("click('#pin');selectP(-1);go(0)")
        summary = self.js("""
          const hint=el('.sj-quick-hint'),label=hint.textContent;
          hint.click();
          return [label,!popup.hidden,popup.textContent.includes('收下剪贴板')];
        """)
        self.assertTrue(summary[1] and summary[2])
        self.assertIn('Alt + 右键',summary[0])
        self.assertIn('连按两下 Alt',summary[0])
        self.js("""
          click('#dismiss');click('#pin');sjDesktop.shortcutResult('passed','F8');
          const mode=el('#captureMode');mode.value='hold';mode.dispatchEvent(new Event('change'));
        """)
        self.assertIn('长按 F8 松开',self.js("return el('.sj-quick-hint').textContent"))
        self.js("sjDesktop.shortcutResult('passed','Alt');click('#pin')")

    def test_hold_requires_release_and_saves_mode(self):
        self.js("""
          const mode=el('#captureMode');
          mode.value='hold';mode.dispatchEvent(new Event('change'));
        """)
        self.assertTrue(self.flush())
        self.assertEqual(self.store.data['captureMode'], 'hold')
        self.assertEqual(self.emit_keys("tap();tap();"), ["idle",False,0])
        self.assertEqual(self.emit_keys("down();"), ["waiting",False,0])
        QTest.qWait(620)
        self.assertEqual(self.emit_keys("up();"), ["passed",False,0])

    def test_candidate_and_mode_commit_together_after_conflict_check(self):
        choose = """
          const choice=el('#mod'), mode=el('#captureMode');
          choice.value='F8';choice.dispatchEvent(new Event('change'));
          mode.value='hold';mode.dispatchEvent(new Event('change'));
        """
        result = self.js(choose + """
          sjDesktop.shortcutResult('waiting','F8');
          return [mod,window.sjCaptureMode,choice.disabled,mode.disabled];
        """)
        self.assertEqual(result, ["Alt","double",True,True])
        self.assertEqual(self.js("""
          sjDesktop.shortcutResult('timeout','F8');
          return [el('#mod').value,el('#captureMode').value,el('#mod').disabled];
        """), ["Alt","double",False])
        hint = "return el('#blank .sj-quick-hint').textContent"
        self.assertEqual(self.js(hint), 'Alt + 右键点选 · 连按两下 Alt 收剪贴板')
        self.js(choose + "sjDesktop.shortcutResult('passed','F8');")
        self.assertEqual(self.js(hint), 'F8 + 右键点选 · 长按 F8 松开 收剪贴板')
        self.assertIn('F8 + 右键', self.js("return el('#toast').textContent"))
        self.assertTrue(self.flush())
        self.assertEqual(self.store.data['collectionKey'], 'F8')
        self.assertEqual(self.store.data['mod'], 'Alt')
        self.assertEqual(self.store.data['captureMode'], 'hold')

    def test_focus_change_closes_trial_but_keeps_external_test_and_quit(self):
        self.js("""
          const box=el('#mod');box.value='F8';box.dispatchEvent(new Event('change'));
          window.dispatchEvent(new Event('blur'));
        """)
        QTest.qWait(60)
        self.assertEqual(self.js("return [menu.hidden,mod,el('#mod').value]"), [True,'Alt','Alt'])
        self.assertEqual(self.js("""
          click('#pin');sjDesktop.shortcutResult('waiting','Alt');
          window.dispatchEvent(new Event('blur'));
          const open=!menu.hidden;
          window.dispatchEvent(new Event('focus'));
          sjDesktop.shortcutResult('timeout','Alt');
          el('#quitConfirm').hidden=false;
          window.dispatchEvent(new Event('blur'));
          return [open,!menu.hidden,!el('#quitConfirm').hidden];
        """), [True,True,True])

    def test_timeout_while_in_another_application_releases_trial(self):
        self.assertEqual(self.js("""
          sjDesktop.shortcutResult('waiting','F8');
          window.dispatchEvent(new Event('blur'));
          const visible=!menu.hidden;
          sjDesktop.shortcutResult('timeout','F8');
          return [visible,menu.hidden,mod];
        """), [True,True,'Alt'])

    def test_close_discards_candidate_and_narrow_controls_are_reachable(self):
        self.js("""
          shelf.style.setProperty('--panel-w','336px');
          shelf.style.setProperty('--panel-h','320px');
          const choice=el('#mod');choice.value='Shift';choice.dispatchEvent(new Event('change'));
          click('#pin');
        """)
        QTest.qWait(100)
        self.js("click('#pin')")
        QTest.qWait(120)
        self.assertEqual(self.js("return [mod,el('#mod').value]"), ['Alt','Alt'])
        self.assertEqual(self.js("""
          return ['mod','captureMode','bindingProbe','checkShortcut','quitApp'].filter(id=>{
            const node=el('#'+id);
            node.scrollIntoView({block:'nearest'});
            const r=node.getBoundingClientRect();
            return r.width<10||r.height<10||node.clientWidth+1<node.scrollWidth||
              !node.contains(document.elementFromPoint(r.left+r.width/2,r.top+r.height/2));
          });
        """), [])
