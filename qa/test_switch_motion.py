"""Test the desktop selection effect on the real, isolated Qt WebEngine page.

Seek the Web Animation timeline to test intermediate pixels without relying
on a particular display refresh rate or delaying a user action.
"""

from unittest.mock import patch

from PySide6.QtTest import QTest

from qa.surface import SurfaceHarness
from shanji.desktop.web import LocalPage


class SwitchMotion(SurfaceHarness):
    def setUp(self):
        super().setUp()
        self.js("""
          sjMotion.cancel();
          if(document.body.classList.contains('library-mode'))click('#hide');
          items=Array.from({length:64},(_,i)=>({
            id:i+1,p:Math.floor(i/24),t:'交付核对 '+(i+1),k:'text',
            todo:i%3===1,star:i%4===3,src:'手动',time:'10:20'
          }));
          history=[{t:'演练记录',src:'已收取',p:0,time:'10:49'}];
          serial=66;selectP(0);go(0);render();
          window.motionBox = node => {
            const b=node.getBoundingClientRect();return [b.x,b.y,b.width,b.height];
          };
          window.motionCenters = group => [...group.querySelectorAll(':scope > button')].every(b=>{
            const [x,y,w,h]=motionBox(b);
            return b.contains(document.elementFromPoint(x+w/2,y+h/2));
          });
          window.freezeSwitch = (selector,ms) => {
            click(selector);
            queueMicrotask(()=>{
              for (const el of document.querySelectorAll('.sj-flight,[data-sj-glide] .sj-plate')) {
                const a=el.getAnimations()[0];
                if (a) {a.pause();a.currentTime=ms;}
              }
            });
          };
        """)
        self.wait_for("!document.body.classList.contains('library-mode')")
        QTest.qWait(90)
        self.js("sjMotion.cancel()")
        if self.js("return matchMedia('(prefers-reduced-motion: reduce)').matches"):
            self.skipTest("System requests reduced motion")

    def tearDown(self):
        self.js(
            "sjMotion.cancel();popup.hidden=true;menu.hidden=true;if(quickActive)sjDesktop.dismissPicker()"
        )
        super().tearDown()

    def wait_for(self, predicate):
        for _ in range(120):
            if self.js("return !!(" + predicate + ")"):
                return
            QTest.qWait(20)
        self.fail(predicate)

    def manager(self):
        self.js("click('#sjSwitch')")
        self.wait_for(
            "document.body.classList.contains('library-mode') && shelf.offsetWidth>600"
        )
        QTest.qWait(130)

    def test_float_highlight_travels_while_state_commits_immediately(self):
        first = self.js("""
          window.oldBounds=[motionBox(shelf),motionBox(el('#list'))];
          const before=motionBox(el('nav [data-tab="0"]'));
          freezeSwitch('nav [data-tab="2"]',47);
          return [tab, before[0],list.querySelectorAll('article').length,q.placeholder];
        """)
        self.assertEqual(first[0], 2)
        self.assertGreater(first[2], 0)
        self.assertIn("收藏", first[3])
        value = self.js("""
          const p=el('nav[data-sj-glide] .sj-plate');
          return [motionBox(p)[0],motionBox(el('nav [data-tab="2"]'))[0],
            el('nav').dataset.sjGlide, motionCenters(el('nav')),
            p.inert,p.getAttribute('aria-hidden'),getComputedStyle(p).pointerEvents,
            JSON.stringify(oldBounds)===JSON.stringify([motionBox(shelf),motionBox(el('#list'))])];
        """)
        self.assertLess(first[1], value[0])
        self.assertLess(value[0], value[1])
        self.assertEqual(value[2:], ["tabs", True, True, "true", "none", True])
        self.js("el('nav[data-sj-glide] .sj-plate').getAnimations()[0].play()")
        self.wait_for(
            "!el('.sj-flight,[data-sj-glide] .sj-plate') && !el('[data-sj-glide]')"
        )
        self.assertTrue(
            self.js(
                """return el('nav [data-tab="2"]').matches('.sel[aria-pressed=true]')"""
            )
        )

    def test_interruption_reverses_in_place_and_only_latest_tab_remains(self):
        self.js("""freezeSwitch('nav [data-tab="3"]',50)""")
        before = self.js("""
          const pos=motionBox(el('nav[data-sj-glide] .sj-plate'))[0];
          freezeSwitch('nav [data-tab="0"]',0);return pos;
        """)
        self.assertLess(
            abs(
                before
                - self.js("return motionBox(el('nav[data-sj-glide] .sj-plate'))[0]")
            ),
            1.0,
        )
        self.js("""
          for(const id of [1,2,3,0,3,1,0,2,1]) click('nav [data-tab="'+id+'"]');
        """)
        self.assertEqual(
            self.js("""
          return [tab,document.querySelectorAll('nav[data-sj-glide] .sj-plate').length,
            el('nav button.sel').dataset.tab,motionCenters(el('nav'))];
        """),
            [1, 1, "1", True],
        )
        self.wait_for("!el('nav[data-sj-glide] .sj-plate')")
        self.assertTrue(self.flush())
        self.assertEqual(self.store.data["tab"], 1)

    def test_manager_tracks_two_vertical_axes_and_keeps_targets(self):
        self.manager()
        self.js("""freezeSwitch('.sj-folder[data-project="2"]',50)""")
        self.assertTrue(
            self.js("""
          const group=el('.sj-projects'), tile=group.querySelector('.sj-plate');
          const y=motionBox(tile)[1];
          return project===2 && group.dataset.sjGlide==='project' && motionCenters(group) &&
            y>motionBox(el('.sj-folder[data-project="0"]'))[1] &&
            y<motionBox(el('.sj-folder[data-project="2"]'))[1];
        """)
        )
        self.js("""freezeSwitch('nav [data-tab="1"]',50)""")
        self.assertEqual(
            self.js("""
          return [project,tab,el('nav').dataset.sjGlide,motionCenters(el('nav')),
            document.querySelectorAll('.sj-folder').length,el('nav').querySelectorAll('button').length];
        """),
            [2, 1, "rail", True, 3, 4],
        )
        self.js("click('#hide')")
        self.wait_for("!document.body.classList.contains('library-mode')")
        self.assertTrue(
            self.js(
                "return !el('.sj-flight,[data-sj-glide] .sj-plate') && motionCenters(el('nav'))"
            )
        )

    def test_picker_ink_has_no_hit_targets_and_never_blocks_enter(self):
        self.js("""
          sjDesktop.importText('收取测试内容');
          input('#drop .fsearch input','项目02');
          freezeSwitch('#drop [data-purpose="1"]',54);
        """)
        self.assertTrue(
            self.js("""
          const group=el('#drop .sj-purpose');
          return group.dataset.sjGlide==='ink' && group.querySelectorAll('button').length===3 &&
            group.querySelectorAll('.sj-ink-label').length===3 && motionCenters(group) &&
            group.querySelector('.sj-ink').inert && sjPicker.mode()===1 &&
            document.activeElement===el('#drop .fsearch input');
        """)
        )
        self.js("""
          const f=el('#drop .fsearch input');
          f.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true,cancelable:true}));
        """)
        self.assertTrue(self.flush())
        self.assertTrue(self.store.data["items"][0]["todo"])
        self.assertEqual(self.store.data["items"][0]["p"], 1)
        self.assertEqual(self.js("return [quickActive,project,tab]"), [False, 0, 0])

    def test_mode_arrow_keys_change_purpose_without_spurious_buttons(self):
        self.js("""
          sjDesktop.importText('新消息');
          const first=el('#drop [data-purpose="0"]');first.focus();
          first.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowRight',bubbles:true}));
        """)
        self.assertEqual(
            self.js("""
          const group=el('.sj-purpose');
          document.activeElement.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowRight',bubbles:true}));
          return [document.activeElement.dataset.purpose,sjPicker.mode(),group.querySelectorAll('button').length];
        """),
            ["2", 2, 3],
        )
        self.js("sjDesktop.dismissPicker()")
        self.wait_for("!document.querySelector('[data-sj-glide]')")

    def test_editor_correction_and_reading_controls(self):
        self.js("""
          detail(items[0]);freezeSwitch('#recordFields [data-purpose="1"]',40);
        """)
        self.assertTrue(
            self.js("""
          return !!el('.record-purpose .sj-tile') && !items[0].todo && motionCenters(el('.record-purpose'));
        """)
        )
        self.js(
            "click('#dismiss');click('[data-act=draft-discard]');putMany([asText('另一条')],0,0)"
        )
        self.assertTrue(self.flush())
        self.wait_for("!el('#toast').hidden && el('#toast .doit')")
        self.js(
            """click('#toast .doit');freezeSwitch('#receiptRoute [data-purpose="2"]',40)"""
        )
        self.assertEqual(
            self.js("""
          return [!!el('#receiptRoute .sj-ink'),!!items[0].star,motionCenters(el('#receiptRoute .intentrow'))];
        """),
            [True, False, True],
        )
        self.js(
            """click('#dismiss');click('#pin');click('#panelMenu [data-reading="large"]')"""
        )
        self.wait_for("document.documentElement.dataset.reading==='large'")
        self.assertTrue(
            self.js(
                "return !!el('.sj-options .sj-flight') && motionCenters(el('.sj-options'))"
            )
        )
        self.js("""click('#panelMenu [data-reading="comfort"]')""")
        self.wait_for("document.documentElement.dataset.reading==='comfort'")

    def test_no_switch_effect_for_search_redraw_or_interrupted_capture(self):
        self.js("""
          click('#find');input('#search input','核对');render({filterOnly:true});
          sjDesktop.importText('给项目乙的测试');
          click('#drop [data-to="1"]');
        """)
        self.assertTrue(self.flush())
        self.assertEqual(
            self.js("""
          return [project,tab,search.value,document.querySelectorAll('nav[data-sj-glide] .sj-plate').length,
            list.getAnimations().length];
        """),
            [0, 0, "核对", 0, 0],
        )

    def test_same_selection_redraw_and_cancel_clear_effects(self):
        self.js("""freezeSwitch('nav [data-tab="1"]',40)""")
        self.js("render();render()")
        self.assertEqual(
            self.js(
                "return document.querySelectorAll('nav[data-sj-glide] .sj-plate').length"
            ),
            1,
        )
        self.js("sjMotion.cancel()")
        self.assertFalse(self.js("return !!el('[data-sj-glide],.sj-flight')"))
        self.assertEqual(self.js("return list.getAnimations().length"), 0)

    def test_same_group_no_stale_effect_after_switch_or_quick_capture(self):
        self.js("""freezeSwitch('nav [data-tab="1"]',58)""")
        self.assertTrue(self.js("return !!el('nav[data-sj-glide] .sj-plate')"))
        self.js("sjDesktop.importText('模拟打断')")
        self.assertTrue(
            self.js(
                "return quickActive && !el('nav[data-sj-glide] .sj-plate') && !list.getAnimations().length"
            )
        )
        self.js("sjDesktop.dismissPicker()")
        self.assertEqual(
            self.js(
                "return [tab,project,!!el('.sj-flight,[data-sj-glide] .sj-plate')]"
            ),
            [1, 0, False],
        )

    def test_rapid_picker_changes_do_not_affect_ime_or_new_selection(self):
        self.js("""
          sjDesktop.importText('折返选择');
          input('#drop .fsearch input','项目02');
          freezeSwitch('#drop [data-purpose="2"]',89);
        """)
        self.js("""freezeSwitch('#drop [data-purpose="1"]',20)""")
        self.assertEqual(
            self.js("""
          const f=el('#drop .fsearch input');
          f.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',isComposing:true,bubbles:true}));
          return [quickActive,sjPicker.mode(),f.value,document.activeElement===f,
             document.querySelectorAll('.sj-ink').length];
        """),
            [True, 1, "项目02", True, 1],
        )
        self.js("""click('#drop [data-to="1"]')""")
        self.assertTrue(self.flush())
        row = self.store.data["items"][0]
        self.assertEqual(
            (row["t"], row["p"], row["todo"], bool(row.get("star"))),
            ("折返选择", 1, True, False),
        )

    def test_redirect_at_exact_middle_lands_without_a_second_flash(self):
        self.js("""
          sjDesktop.importText('中途选中待办');
          freezeSwitch('#drop [data-purpose="2"]',50);
        """)
        self.js("""
          const a=el('#drop .sj-ink').getAnimations()[0];
          const left=motionBox(el('#drop [data-purpose="0"]'))[0];
          const middle=motionBox(el('#drop [data-purpose="1"]'))[0];
          const right=motionBox(el('#drop [data-purpose="2"]'))[0];
          let lo=0,hi=a.effect.getTiming().duration;
          for(let i=0;i<18;i++){
            const t=(lo+hi)/2; a.currentTime=t;
            const x=left+(right-left)*a.effect.getComputedTiming().progress;
            if (x<middle) lo=t;else hi=t;
          }
          click('#drop [data-purpose="1"]');
        """)
        self.assertEqual(
            self.js("""
          return [sjPicker.mode(),!!el('#drop [data-sj-glide]'),!!el('.sj-ink'),
            getComputedStyle(el('#drop [data-purpose="1"]')).color];
        """),
            [1, False, False, "rgb(255, 255, 255)"],
        )

    def test_project_byline_does_not_move_with_incoming_text(self):
        self.js("""
          selectP(-1);go(1);sjMotion.cancel();
        """)
        QTest.qWait(360)
        self.js("""
          freezeSwitch('nav [data-tab="0"]',40);
          queueMicrotask(()=>{
            for(const a of list.getAnimations({subtree:true})){a.pause();a.currentTime=20;}
          });
        """)
        self.assertTrue(
            self.js("""
          const buttons=[...list.querySelectorAll('.labelP')];
          const title=list.querySelector('.bodytext > b, .bodytext > p');
          return !!buttons.length && !!title && buttons.every(b=>{
            const body=b.closest('.bodytext');
            return body && !body.getAnimations().length && !b.getAnimations().length;
          });
        """)
        )

    def test_resize_cannot_drag_an_old_selection_overlay_onto_another_slot(self):
        self.js("""freezeSwitch('nav [data-tab="2"]',60)""")
        self.js("""
          shelf.classList.add('resizing');
          shelf.style.setProperty('--panel-w','336px');
          shelf.style.setProperty('--panel-h','320px');
          sjMotion.cancel();go(3);
        """)
        QTest.qWait(90)
        self.assertTrue(
            self.js(
                "return tab===3 && !el('.sj-flight,[data-sj-glide] .sj-plate') && motionCenters(el('nav'))"
            )
        )
        self.js("shelf.classList.remove('resizing')")


class ReducedMotion(SurfaceHarness):
    @classmethod
    def setUpClass(cls):
        # Inject a media query double into this isolated page only, without
        # changing Windows accessibility settings.
        original = LocalPage.inject_scripts

        def install(page, scripts):
            page.runJavaScript("""
              window.testMotionQuery=Object.assign(new EventTarget(),{matches:true});
              const systemMedia=window.matchMedia.bind(window);
              window.matchMedia=s=>s.includes('prefers-reduced-motion')?testMotionQuery:systemMedia(s);
            """)
            return original(page, scripts)

        with patch.object(LocalPage, "inject_scripts", install):
            super().setUpClass()

    def test_system_reduction_preserves_file_and_tab_action(self):
        self.js("""
          go(1);sjDesktop.importText('减少动画');
          click('#drop [data-purpose="2"]');
        """)
        self.assertEqual(
            self.js(
                "return [tab,sjPicker.mode(),!!el('.sj-flight,[data-sj-glide] .sj-plate')]"
            ),
            [1, 2, False],
        )
        self.js("""click('#drop [data-to="1"]')""")
        self.assertTrue(self.flush())
        self.assertTrue(self.store.data["items"][0]["star"])
        self.assertEqual(
            self.js("return [project,tab,!!el('[data-sj-glide]')]"), [0, 1, False]
        )

    def test_changing_preference_stops_in_progress_effects(self):
        self.js("""
          testMotionQuery.matches=false;testMotionQuery.dispatchEvent(new Event('change'));
          go(2);
          queueMicrotask(()=>document.querySelector('.sj-flight,[data-sj-glide] .sj-plate')?.getAnimations()[0]?.pause());
        """)
        self.assertTrue(self.js("return !!el('nav[data-sj-glide] .sj-plate')"))
        self.js(
            "testMotionQuery.matches=true;testMotionQuery.dispatchEvent(new Event('change'))"
        )
        self.assertEqual(
            self.js(
                "return [!!el('.sj-flight,[data-sj-glide] .sj-plate'),list.getAnimations().length,tab]"
            ),
            [False, 0, 2],
        )
