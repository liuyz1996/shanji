"""Visible-control regressions on a synthetic workspace and deterministic backgrounds."""

from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtTest import QTest

from qa.surface import SurfaceHarness


def luminance(color):
    def linear(value):
        return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4

    return sum(
        linear(channel) * weight
        for channel, weight in zip(color.getRgbF()[:3], (0.2126, 0.7152, 0.0722))
    )


def contrast(image, bounds):
    """Use real composited foreground/background pixels, independent of CSS tokens."""
    x, y, width, height = [round(v * image.devicePixelRatio()) for v in bounds]
    shades = sorted(
        luminance(image.pixelColor(i, j))
        for i in range(x + 1, x + width - 1)
        for j in range(y + 1, y + height - 1)
    )
    return (shades[int(len(shades) * 0.85)] + 0.05) / (shades[len(shades) // 25] + 0.05)


class LayoutContrast(SurfaceHarness):
    def setUp(self):
        super().setUp()
        self.js("""
          projects[0]='宏达科技 / 商务'; projects[1]='恒大电子 / 门锁主板';
          projects[2]='帆辰 / 车载 / 电源 / TYPE-C / 样机 / EMC';
          add({...asText('待整理'),p:-2,explicit:true},0,true);
          add(asText('报价 01'),0,true);add(asText('催单 02'),0,true);
          render();el('#toast').hidden=true;
        """)

    def tearDown(self):
        self.js("""
          menu.hidden=true;search.value='';search.blur();
          document.body.style.removeProperty('background');
          document.documentElement.dataset.reading='comfort';
          document.documentElement.style.removeProperty('--panel-alpha');
          if(document.body.classList.contains('library-mode'))click('#hide');
        """)
        QTest.qWait(390)
        super().tearDown()

    def manager(self):
        self.js("click('#sjSwitch')")
        QTest.qWait(430)
        self.assertTrue(
            self.js("return document.body.classList.contains('library-mode')")
        )

    def test_search_has_separate_targets(self):
        self.manager()
        for project_id in [0, 1, 2, -1]:
            self.js(f"selectP({project_id})")
            misses = self.js("""
          const id=project;
          const misses=[];
          function hit(s) {
            const n=el(s),r=n.getBoundingClientRect();
            return n.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));
          }
          for (const size of ['standard','comfort','large']) {
            document.documentElement.dataset.reading=size;
            for (const width of [600,656,678,692,776,859,865]) {
              shelf.style.setProperty('--panel-w',width+'px');
              shelf.style.setProperty('--panel-h',width<700?'483px':'701px');
                search.blur();search.value='';
                if(search.offsetWidth < 88)misses.push([size,width,id,'idle',search.offsetWidth]);
                search.focus();search.value='催单';
                const needed=['#pickP','#search input','#search button:last-child','#sjType','#windowPin','#pin','#hide'];
                if(id!==-1)needed.push('#searchAllProjects');
                if(search.offsetWidth < 100)misses.push([size,width,id,'text',search.offsetWidth]);
                for(const s of needed)if(!hit(s))misses.push([size,width,id,s]);
            }
          }
          return {n:misses.length,examples:misses.slice(0,6)};
            """)
            self.assertEqual(misses, {"n": 0, "examples": []})

    def test_pointer_clear_preserves_current_project(self):
        self.manager()
        for width, word in [(678, "报价"), (865, "催单")]:
            with self.subTest(width=width):
                self.js(f"""
                    menu.hidden=true;selectP(0);go(0);
                    shelf.style.setProperty('--panel-w','{width}px');
                    search.focus();input('#search input','{word}');
                """)
                QTest.qWait(220)
                self.assertEqual(
                    self.js("return list.querySelectorAll('.sj-record').length"), 1
                )
                coords = self.js("""
                    const r=el('#search button:last-child').getBoundingClientRect();
                    return [r.x+r.width/2,r.y+r.height/2].map(Math.round);
                """)
                target = self.window.view.focusProxy()
                point = target.mapFrom(self.window.view, QPoint(*coords))
                QTest.mouseClick(target, Qt.LeftButton, Qt.NoModifier, point)
                QTest.qWait(200)
                self.assertEqual(
                    self.js("""
                   return [menu.hidden,search.value,project,list.querySelectorAll('.sj-record').length];
                """),
                    [True, "", 0, 2],
                )

    def test_receipt_yields_to_settings(self):
        self.js("putMany([asText('测试回执')],0,1)")
        self.assertTrue(self.flush())
        self.assertTrue(
            self.js("""
          const notice=el('#toast');
          const active=()=>!notice.hidden&&getComputedStyle(notice).visibility==='visible';
          if(!active()||!notice.querySelector('button'))return false;
          click('#pin');
          const safe=!menu.hidden&&!active();
          click('#pin');
          return safe&&menu.hidden&&active();
        """)
        )

    def test_high_transparency_contrast(self):
        self.js("""
          selectP(2);go(0);
          shelf.style.setProperty('--panel-w','358px');
          shelf.style.setProperty('--panel-h','349px');
          document.documentElement.dataset.reading='large';
        """)
        for background in ["#12171a", "#ffffff"]:
            self.js(f"""
              document.body.style.setProperty('background','{background}','important');
              const t=el('#transparency');t.value=80;t.dispatchEvent(new Event('input'));
            """)
            self.js("""
              sjMotion.cancel();window.qaContrastFrame=false;
              document.fonts.ready.then(()=>requestAnimationFrame(()=>requestAnimationFrame(()=>{
                window.qaContrastFrame=true;
              })));
            """)
            for _ in range(80):
                if self.js("return window.qaContrastFrame"):
                    break
                QTest.qWait(20)
            self.assertTrue(self.js("return window.qaContrastFrame"))
            QTest.qWait(300)
            box, rects, alpha = self.js("""
              const r=shelf.getBoundingClientRect();
              const bounds=['#pickP b','#pickP small','#windowPin svg','nav button:nth-child(2) span',
                '#blank b','.sj-quick-hint'].map(selector=>{
                 const n=el(selector).getBoundingClientRect();
                 return [selector,[n.x-r.x,n.y-r.y,n.width,n.height]];
              });
              return [[r.x,r.y,r.width,r.height].map(Math.round),bounds,+getComputedStyle(shelf).getPropertyValue('--panel-alpha')];
            """)
            self.assertAlmostEqual(alpha, 0.20)
            pos = self.window.view.mapTo(self.window, QPoint(*box[:2]))
            image = self.window.grab(QRect(pos.x(), pos.y(), *box[2:])).toImage()
            for key, bounds in rects:
                with self.subTest(background=background, key=key):
                    self.assertGreaterEqual(
                        contrast(image, bounds), 3 if "svg" in key else 4.5
                    )
            if background == "#12171a":
                self.assertLess(
                    luminance(
                        image.pixelColor(
                            round(8 * image.devicePixelRatio()),
                            round(155 * image.devicePixelRatio()),
                        )
                    ),
                    0.18,
                )
