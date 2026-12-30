"""The source and scope are independent. Exercise the actual Qt hit targets."""
from PySide6.QtTest import QTest

from qa import test_usability as pointer
from qa.surface import SurfaceHarness


class SourceScope(SurfaceHarness):
    tap = pointer.Usability.tap

    def setUp(self):
        super().setUp()
        self.actions = []
        self.js("""
          projects=['青禾电器 / 智能照明','宏达科技 / 商务'];
          pinnedIds=[0,1];usedIds=[0,1];syncKeys();
          items=['确认门禁板接口定义','对账单','样机通知'].map((t,i)=>({
            id:i+1,t,src:i===0?'微信':'邮件',p:i===2?1:0,k:'text',time:'12:30',star:true
          }));
          serial=4;selectP(0);go(0);
          window.qaFilters=()=>[project,tab,origin,el('#origin').value,el('#sjSource').value,search.value];
          window.qaFilter=source=>{
            el('#sjSource').value=source;el('#sjSource').dispatchEvent(new Event('change'));
          };
          qaFilter('邮件');click('#find');input('#search input','门禁');
        """)

    def tearDown(self):
        self.js("""
          document.documentElement.dataset.reading='comfort';
          if (!el('#toast').hidden) el('#toast').hidden=true;
          q.value='';selectP(0);go(0);
        """)
        super().tearDown()

    def test_remove_source_leaves_the_original_query(self):
        self.assertEqual(self.js("return qaFilters()"), [0,0,'邮件','邮件','邮件','门禁'])
        self.assertEqual(self.js("return el('#removeSource').innerText"), '移除「邮件」筛选')
        self.tap('#removeSource')
        self.assertEqual(self.js("return qaFilters()"), [0,0,'','','','门禁'])
        self.assertEqual(self.js("return [el('#list article').dataset.id,list.querySelectorAll('article').length]"),
                         ['1',1])
        self.js("qaFilter('邮件')")
        self.tap('#clearFilters')
        self.assertEqual(self.js("return qaFilters()"), [0,0,'','','',''])
        self.assertEqual(self.js("return list.querySelectorAll('article').length"), 2)

    def test_wide_scope_keeps_mail_until_explicitly_removed(self):
        self.tap('#searchAllProjects')
        self.assertEqual(self.js("return qaFilters()"), [-1,0,'邮件','邮件','邮件','门禁'])
        self.tap('#removeSource')
        self.assertEqual(self.js('return qaFilters()'), [-1,0,'','','','门禁'])
        self.js("go(2);qaFilter('邮件');click('#find');input('#search input','门禁')")
        self.tap('#removeSource')
        self.assertEqual(self.js('return qaFilters()'), [-1,2,'','','','门禁'])
        self.js("qaFilter('邮件');go(3)")
        self.assertEqual(self.js('return qaFilters()'), [-1,3,'','','',''])
        self.assertTrue(self.js("return el('#sjSource').closest('label').hidden && !el('#removeSource')"))

    def test_source_text_and_controls_fit_with_receipt_and_long_draft(self):
        self.js("input('#search input','对账');click('article [data-act=star]')")
        self.assertTrue(self.flush())
        QTest.qWait(100)
        self.assertTrue(self.js("return !el('#starReceipt').hidden"))
        checks=self.js("""
          const fails=[];
          for(const reading of ['standard','comfort','large']) {
            document.documentElement.dataset.reading=reading;
            for(const width of [336,356,380,410,460,520]) {
              shelf.style.setProperty('--panel-w',width+'px');
              const source=el('#sjSource'),css=getComputedStyle(source);
              const available=source.clientWidth-parseFloat(css.paddingLeft)-parseFloat(css.paddingRight);
              if(css.color==='rgba(0, 0, 0, 0)' || available<2*parseFloat(css.fontSize))
                fails.push([reading,width,'invisible',available,css.fontSize]);
              for (const selector of ['#sjSource','#search input','#searchAllProjects',
                   '#search button:last-child','#starReceipt button']) {
                const n=el(selector),b=n.getBoundingClientRect();
                if (b.width<20 || !n.contains(document.elementFromPoint(b.x+b.width/2,b.y+b.height/2)))
                  fails.push([reading,width,selector,b.width]);
              }
            }
          }
          return fails;
        """)
        self.assertEqual(checks, [])
        self.tap('#starReceipt button')
        self.assertTrue(self.js("return items[1].star"))

    def test_manager_heading_remains_in_place_while_starring(self):
        self.js("""
          qaFilter('');go(0);click('#sjSwitch');
        """)
        # The entry effect moves the title paint for 260 ms. Measure after it
        # finishes, then compare the same controls before and after a star click.
        for _ in range(90):
            QTest.qWait(35)
            ready=self.js("""
              return document.body.classList.contains('library-mode') &&
                el('.sj-title').getAnimations({subtree:true}).every(a=>a.playState==='finished') &&
                el('.sj-title h1').getBoundingClientRect().width>0
            """)
            if ready:
                QTest.qWait(80)
                if self.js("return !el('.sj-title').getAnimations({subtree:true}).length"):
                    break
        else:
            self.fail("manager heading animation did not finish")
        try:
            before=self.js("""
              window.qaHeading=()=>['.sj-title h1','.sj-search','#list','article [data-act=star]'].map(s=>{
                const r=el(s).getBoundingClientRect();
                return [r.x,r.y,r.width,r.height];
              });
              return qaHeading();
            """)
            self.assertGreater(before[0][2],0)
            self.js("click('article [data-act=star]')")
            self.assertTrue(self.flush())
            QTest.qWait(170)
            self.assertTrue(self.js("return !el('#starReceipt').hidden"))
            after=self.js("return qaHeading()")
            self.assertEqual(before[0],after[0])
            self.assertEqual(before[2:],after[2:])
            self.assertLessEqual(abs(before[1][0]-after[1][0]),1)
            misses=self.js("""
              const failures=[];
              for (const font of ['standard','comfort','large']) {
                document.documentElement.dataset.reading=font;
                for (const width of [600,656,692,776,810,820,865,902]) {
                  shelf.style.setProperty('--panel-w',width+'px');
                  for(const selector of ['.sj-title h1','#search input','#sjSource','#starReceipt button']) {
                    const n=el(selector),b=n.getBoundingClientRect();
                    if (b.width<24 || !n.contains(document.elementFromPoint(b.x+b.width/2,b.y+b.height/2)))
                      failures.push([width,font,selector,b.width]);
                  }
                }
              }
              return failures;
            """)
            self.assertEqual(misses,[])
        finally:
            self.js("document.documentElement.dataset.reading='comfort';click('#hide')")
            QTest.qWait(480)

    def test_footer_does_not_jump_at_the_narrow_breakpoint(self):
        failures=self.js("""
          const failures=[];
          for (const id of [0,-1]) {
            selectP(id);go(0);
            for (const font of ['standard','comfort','large']) {
              document.documentElement.dataset.reading=font;
              let reference;
              for(const width of [410,390,385,384,383,357,336,385,410]) {
                shelf.style.setProperty('--panel-w',width+'px');
                const right=shelf.getBoundingClientRect().right;
                const insets=['#quick','#quick [title="添加"]','#sjCollect'].map(
                  s=>Math.round(right-el(s).getBoundingClientRect().left+(s==='#quick'? -el(s).offsetWidth:0)));
                reference??=insets;
                if (insets.some((n,i)=>Math.abs(n-reference[i])>1)) failures.push([id,font,width,insets]);
                const pill=el('#quickTarget');
                if (id===-1 && pill.scrollWidth>pill.clientWidth+1) failures.push([width,'clipped target']);
              }
            }
          }
          return failures;
        """)
        self.assertEqual(failures,[])

    def test_short_window_can_show_both_filter_actions_without_scrolling(self):
        results=self.js("""
          const failures=[];
          for (const font of ['standard','comfort','large']) {
            document.documentElement.dataset.reading=font;
            for (const h of [320,336,380,410,420,424,438,470,490,548]) {
              shelf.style.setProperty('--panel-w','336px');
              shelf.style.setProperty('--panel-h',h+'px');
              list.scrollTop=0;
              const box=list.getBoundingClientRect();
              const hint=el('#blank .sj-empty-advice');
              if (!hint || (h===320 && hint.offsetHeight) || (h===548 && !hint.offsetHeight))
                failures.push([font,h,'advice visibility']);
              for (const sel of ['#removeSource','#clearFilters']) {
                const n=el(sel),b=n.getBoundingClientRect();
                if (b.top<box.top-1 || b.bottom>box.bottom+1 || b.height<27 ||
                    !n.contains(document.elementFromPoint(b.x+b.width/2,b.y+b.height/2)))
                  failures.push([sel,font,h,b.top-box.top,b.bottom-box.bottom]);
              }
            }
          }
          return failures;
        """)
        self.assertEqual(results, [])

    def test_unfiled_chip_does_not_cover_send_or_attach(self):
        result=self.js("""
          click('#searchAllProjects');
          input('#quick input','这是一个测试长草稿，留在当前客户下继续输入');
          click('#quickTarget');click('#projectChooser [data-to="0"]');
          const misses=[];
          for (const reading of ['standard','comfort','large']) {
            document.documentElement.dataset.reading=reading;
            for (const width of [336,356,380,388,410,438]) {
              shelf.style.setProperty('--panel-w',width+'px');
              for(const sel of ['#quick input','#quickTarget','#sjAttach','#quick [title="添加"]','#sjCollect']) {
                const n=el(sel),b=n.getBoundingClientRect();
                if(b.width<(n===q?44:26) || !n.contains(document.elementFromPoint(b.x+b.width/2,b.y+b.height/2)))
                  misses.push([reading,width,sel,b.width]);
              }
            }
          }
          return misses;
        """)
        self.assertEqual(result, [])
        self.js("click('#quickTarget');click('#projectChooser [data-cmd=none]');q.value=''")
