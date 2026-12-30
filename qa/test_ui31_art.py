"""UI 03.1 visual and motion checks in the isolated Qt desktop.

No checkout of the external design bundle is required. The signed-off symbol
data is pinned in rendered order so accidental reversion to an old path or a
hard-coded color cannot pass as the new design.
"""

import json
from hashlib import sha256
from unittest.mock import patch

from qa.surface import SurfaceHarness
from shanji.desktop.web import LocalPage

GLYPHS = [
    "Library",
    "Task",
    "Star",
    "History",
    "CaptureIn",
    "OpenManager",
    "Pin",
    "Search",
    "Sliders",
    "Folder",
    "ArrowUp",
    "Paperclip",
    "AllProjects",
    "Plus",
    "Ellipsis",
]
APPROVED = "ca888a5f05236550bd1908e07273becce0f9fcced702131c7ccca16ce8388ada"


class InterfaceArt(SurfaceHarness):
    @classmethod
    def setUpClass(cls):
        # Control the JS animation gate on this page only. The host user's
        # accessibility settings and Qt application are left untouched.
        original = LocalPage.inject_scripts

        def install(page, scripts):
            page.runJavaScript("""
                const systemMedia=window.matchMedia.bind(window);
                window.artReduce=Object.assign(new EventTarget(),{matches:false});
                window.artForced=Object.assign(new EventTarget(),{matches:false});
                window.matchMedia=s=>s.includes('prefers-reduced-motion')?artReduce:
                  s.includes('forced-colors')?artForced:systemMedia(s);
            """)
            return original(page, scripts)

        with patch.object(LocalPage, "inject_scripts", install):
            super().setUpClass()

    def setUp(self):
        super().setUp()
        self.js("""
            window.artRect=n=>{const b=n.getBoundingClientRect();return [b.x,b.y,b.width,b.height]};
            window.artHit=n=>{
              const [x,y,w,h]=artRect(n);
              return w>0&&h>0&&n.contains(document.elementFromPoint(x+w/2,y+h/2));
            };
            window.artEffect=(n,d)=>n?.getAnimations().find(a=>a.effect.getTiming().duration===d);
            window.artStop=(n,d)=>{
              const a=artEffect(n,d);
              if(!a)return false;
              a.pause();a.currentTime=d*.4;return true;
            };
            sjMotion.cancel();
        """)

    def tearDown(self):
        self.js("""
            for(const media of [artReduce,artForced]){
                media.matches=false;media.dispatchEvent(new Event('change'));
            }
            if(quickActive)sjDesktop.dismissPicker();
            menu.hidden=popup.hidden=true;
            sjMotion.cancel();
        """)
        super().tearDown()

    def test_exact_symbols_and_four_sizes(self):
        sample = self.js(
            "const names="
            + json.dumps(GLYPHS)
            + ";"
            + """
            const probe=document.createElement('div');
            probe.style.cssText='position:fixed;left:0;top:0;pointer-events:none;visibility:hidden';
            document.body.appendChild(probe);
            const failures=[];
            try{
              for(const size of [16,20,24,32]){
                probe.innerHTML=names.map(name=>ic(name,size)).join('');
                [...probe.children].forEach((n,i)=>{
                  const [, ,w,h]=artRect(n), box=n.getBBox();
                  if(w!==size || h!==size || n.getAttribute('aria-hidden')!=='true' ||
                    n.getAttribute('stroke')!=='currentColor'||!n.querySelector('.sj-glyph')||
                    box.x<0||box.y<0||box.x+box.width>24||box.y+box.height>24||
                    box.width<9||box.height<2)failures.push([names[i],size]);
                });
              }
            }finally{probe.remove()}
            return [names.map(name=>icons[name]),icons.Folder===icons.FolderOpen,failures];
        """
        )
        self.assertEqual(sha256("\n".join(sample[0]).encode()).hexdigest(), APPROVED)
        self.assertTrue(sample[1])
        self.assertEqual(sample[2], [])

    def test_named_actions_and_history_contrast(self):
        self.assertEqual(
            self.js("""
            go(3);
            const selectors=['#windowPin','#pin','#hide','#sjSwitch','#sjAttach','#sjCollect',
              '#quick button:not([type=button])','#find','nav [data-tab]'];
            return selectors.filter(s=>{
              const buttons=[...document.querySelectorAll(s)];
              return !buttons.length || buttons.some(n=>{
                const name=n.getAttribute('aria-label')||n.title||n.textContent;
                return !name.trim()||!n.querySelector('svg[aria-hidden=true]');
              });
            });
        """),
            [],
        )
        self.assertTrue(
            self.js("""
            sjMotion.cancel();
            const logo=el('#logo'), img=logo.querySelector('img');
            if(!logo.matches('button[aria-label]')||!artHit(logo)||!img?.complete||
              img.naturalWidth!==128 || img.alt!=='')return false;
            const clock=el('nav button.sel .sj-glyph-history');
            const face=getComputedStyle(clock.querySelector('.sj-form'));
            const hands=getComputedStyle(clock.querySelector('.sj-detail'));
            return +face.fillOpacity<.25 && hands.stroke===hands.color &&
              [...document.querySelectorAll('nav [data-tab]')].every(artHit);
        """)
        )

    def test_high_contrast_fallback_keeps_selected_symbols_readable(self):
        # Exercise the forced-colors styles explicitly without changing the
        # system theme. This does not emulate OS palette remapping.
        self.assertTrue(
            self.js("""
            const css=[...document.styleSheets].find(s=>s.href?.endsWith('/symbols.css'));
            const rules=[...css.cssRules].filter(r=>r.media?.mediaText.includes('forced-colors'));
            const original=rules.map(r=>r.media.mediaText);
            if(!rules.length)return false;
            try{
              rules.forEach(r=>r.media.mediaText='all');
              const active=el('nav button.sel');
              const shape=getComputedStyle(active.querySelector('.sj-form'));
              const detail=getComputedStyle(active.querySelector('.sj-detail'));
              return getComputedStyle(active).outlineStyle==='solid' &&
                +shape.fillOpacity<.25 && detail.stroke===detail.color;
            }finally{rules.forEach((r,i)=>r.media.mediaText=original[i])}
        """)
        )

    def test_cancellation_invalidates_pending_and_running_effects(self):
        self.js("""
            go(1);sjMotion.cancel();
            sjDesktop.importText('测试');click('#drop [data-purpose="1"]');
            sjMotion.cancel();
        """)
        self.assertTrue(
            self.js("""
            return !el('[data-sj-glide],.sj-flight') && !list.getAnimations().length &&
              tab===1 && sjPicker.mode()===1;
        """)
        )

    def test_correction_ink_is_inert_and_tracks_a_reversal(self):
        self.js("""
            sjDesktop.importText('演练收取');
            click('#drop [data-purpose="2"]');
            queueMicrotask(()=>{
              const a=el('#drop .sj-ink').getAnimations()[0];a.pause();a.currentTime=85;
            });
        """)
        self.assertTrue(
            self.js("""
            const ink=el('#drop .sj-ink'), group=el('#drop .sj-purpose');
            const active=group.querySelector('[aria-pressed=true]');
            const clone=ink.children[2].querySelector('svg');
            window.artBackground=getComputedStyle(ink).backgroundImage;
            const paintWidth=parseFloat(getComputedStyle(ink).backgroundSize);
            return artBackground.startsWith('linear-gradient(') &&
              Math.abs(paintWidth-artRect(active)[2])<1 &&
              ink.inert && ink.ariaHidden==='true' && active.dataset.purpose==='2' &&
              !!artEffect(active.querySelector('svg'),325) && !!artEffect(clone,325) &&
              [...group.querySelectorAll('button')].every(artHit);
        """)
        )
        self.js("""
            click('#drop [data-purpose="0"]');
            queueMicrotask(()=>artStop(el('#drop .sj-ink'),210));
        """)
        self.assertTrue(
            self.js("""
            const btn=el('#drop [data-purpose="0"]'), ink=el('#drop .sj-ink');
            if(!artEffect(ink,210)||sjPicker.mode()!==0)return false;
            sjMotion.cancel();
            return !el('.sj-flight') && !el('[data-sj-glide]') &&
              getComputedStyle(btn).backgroundImage===artBackground;
        """)
        )

    def test_sheet_chrome_animates_without_displacing_targets(self):
        self.js("""
            add(asText('本地演练'),0,true);
            detail(items[0]);
            queueMicrotask(()=>{
              window.artStarted=artStop(popup.querySelector('strong'),260);
              window.artBoxes=[popup,el('#dismiss'),el('#edit')].map(artRect);
            });
        """)
        self.assertTrue(
            self.js("""
            const dismiss=el('#dismiss');
            sjMotion.cancel();
            return artStarted && artHit(dismiss) &&
              JSON.stringify(artBoxes)===JSON.stringify([popup,dismiss,el('#edit')].map(artRect)) &&
              !artEffect(popup.querySelector('strong'),260);
        """)
        )
        self.js("click('#dismiss');click('#pin')")
        self.assertTrue(
            self.js("""
            const slider=el('#transparency'), before=artRect(slider);
            const playing=[...menu.querySelectorAll('svg')].some(n=>artStop(n,260));
            sjMotion.cancel();
            return playing&&JSON.stringify(before)===JSON.stringify(artRect(slider));
        """)
        )

    def test_star_and_corner_are_scoped_to_the_rendered_file(self):
        self.assertTrue(
            self.js("""
            add(asText('另一份资料'),0,true);
            add({t:'演练图纸.pdf',k:'file',src:'文件',sub:'本地文件'},0,true);
            go(0);
            const selector='#list [data-act=star]';
            const before=artRect(el(selector));
            click(selector);
            const first=el(selector),icon=first.querySelector('svg');
            const mark=el('#list .attachmentIcon .sj-ticket');
            return first.matches('[data-sj-spark].starred')&&
              getComputedStyle(first,'::before').pointerEvents==='none' &&
              document.querySelectorAll('[data-sj-spark]').length===1 &&
              artStop(icon,390)&&artStop(mark,240)&&artHit(first)&&
              JSON.stringify(before)===JSON.stringify(artRect(first));
        """)
        )
        self.assertTrue(
            self.js("""
            sjMotion.cancel();
            if(el('[data-sj-spark]'))return false;
            click('#list [data-act=star]');
            return !el('#list .sj-ticket,[data-sj-spark]')&&
              !!artEffect(el('#list [data-act=star] svg'),195);
        """)
        )

    def test_composition_and_accessibility_cancel_in_flight_motion(self):
        self.js("""
            sjDesktop.importText('转场演练');
            click('#drop [data-purpose="1"]');
            queueMicrotask(()=>{
              const a=el('#drop .sj-ink').getAnimations()[0];a.pause();a.currentTime=51;
            });
        """)
        self.assertTrue(
            self.js("""
            const active=document.activeElement, ink=el('.sj-ink');
            active.dispatchEvent(new CompositionEvent('compositionstart',{bubbles:true}));
            const result=!!ink&&!ink.isConnected&&active===document.activeElement;
            active.dispatchEvent(new CompositionEvent('compositionend',{bubbles:true}));
            return result;
        """)
        )
        for media in ("artReduce", "artForced"):
            with self.subTest(media=media):
                self.js(f"""
                    const setting={media};
                    setting.matches=true;setting.dispatchEvent(new Event('change'));
                    click('#drop [data-purpose="2"]');
                """)
                self.assertTrue(
                    self.js("""
                    return sjPicker.mode()===2&&!el('.sj-flight,[data-sj-glide]') &&
                      [...document.querySelectorAll('.sj-purpose button')].every(artHit);
                """)
                )
                self.js(f"""
                    const setting={media};
                    setting.matches=false;setting.dispatchEvent(new Event('change'));
                    click('#drop [data-purpose="0"]');
                """)
