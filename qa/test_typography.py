"""Check text fit and hit targets in the isolated desktop project pickers."""
import json

from PySide6.QtTest import QTest

from qa.surface import SurfaceHarness


class Typography(SurfaceHarness):
    def test_desktop_uses_bundled_chinese_face(self):
        result = self.js("""
          click('#pickP');
          const face = [...document.fonts].find(f => f.family === 'Shanji SC');
          const controls = ['#pickP', 'nav button', '#quick input', '#popup strong',
                            '.fsearch input', '.fgtitle', '.ffoot button', '#mod'];
          return [face?.status, controls.filter(s =>
            !getComputedStyle(el(s)).fontFamily.includes('Shanji SC'))];
        """)
        self.assertEqual(result, ['loaded', []])

    def assert_readable(self, selector, count):
        # A short window may legitimately scroll vertically. Bring each control
        # into view, then check its content and bounds against the cropped panel.
        result = self.js("""
          const nodes = [...document.querySelectorAll(%s)];
          const bounds = shelf.getBoundingClientRect();
          const clipped = nodes.filter(node => {
            node.scrollIntoView({block:'nearest'});
            const box = node.getBoundingClientRect();
            if (!box.width || !box.height || box.left < bounds.left-1 ||
                box.right > bounds.right+1 || box.top < bounds.top-1 ||
                box.bottom > bounds.bottom+1 || node.scrollWidth > node.clientWidth+1 ||
                node.scrollHeight > node.clientHeight+1) return true;
            if (node.matches('input')) {
              const s=getComputedStyle(node,'::placeholder');
              const ctx=document.createElement('canvas').getContext('2d');
              ctx.font=s.fontWeight+' '+s.fontSize+' '+s.fontFamily;
              ctx.letterSpacing=s.letterSpacing;
              const field=getComputedStyle(node);
              const room=node.clientWidth-parseFloat(field.paddingLeft)-parseFloat(field.paddingRight);
              if (ctx.measureText(node.placeholder).width > room+1) return true;
            }
            // Nested labels in the import picker delegate hits to their button.
            const target=node.closest('button') || node;
            return !target.contains(document.elementFromPoint(
              box.left+box.width/2,box.top+box.height/2));
          });
          return [nodes.length,clipped.map(n=>n.placeholder||n.textContent)];
        """ % json.dumps(selector))
        self.assertEqual(result, [count, []], selector)

    def test_single_recent_project(self):
        self.js("""
          shelf.style.setProperty('--panel-w','424px');
          shelf.style.setProperty('--panel-h','536px');
          projects=['VPN']; pinnedIds=[]; usedIds=[0]; syncKeys(); selectP(0);
          click('#pickP');
        """)
        QTest.qWait(150)
        self.assert_readable('#shelf nav button, #quick input', 5)
        self.assert_readable('#popup > .row > strong', 1)
        self.assert_readable('#projectChooser .fgtitle, #projectChooser .fnothing, '
                             '#projectChooser .fsearch input, #projectChooser [data-to]', 5)
        self.assert_readable('#projectChooser .ffoot button', 4)

    def test_project_actions_at_small_and_default_size(self):
        for width, height in ((336, 320), (356, 572)):
            with self.subTest(width=width):
                self.js(f"""
                  shelf.style.setProperty('--panel-w','{width}px');
                  shelf.style.setProperty('--panel-h','{height}px');
                  click('#pickP');
                """)
                QTest.qWait(150)
                self.assert_readable('#projectChooser .fsearch input, #projectChooser .ffoot button', 5)
                self.js("click('#projectChooser [data-cmd=new]')")
                QTest.qWait(100)
                self.assert_readable('#projectName, #backPick, #okProject', 3)
                self.js("click('#dismiss')")

    def test_wrapped_import_name_and_purposes(self):
        self.js("""
          projects[0]='客户交付与产品研发联合评审文档归档'.repeat(2);
          sjDesktop.importText('模拟交付清单');
        """)
        QTest.qWait(150)
        self.assert_readable('#drop [data-to="0"]', 3)
        self.assert_readable('#drop [data-to="0"] span, #drop [data-to="0"] small', 2)
        self.assert_readable('#drop .ffoot button', 3)
