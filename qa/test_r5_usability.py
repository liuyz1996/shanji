"""Cross-project cards, quick entry and favorites in an isolated WebEngine."""

from PySide6.QtTest import QTest

from qa.surface import SurfaceHarness


class UsabilityR5(SurfaceHarness):
    def test_task_identity_and_undo(self):
        self.js("""
          projects.splice(0,2,'宏达 / 门禁','青禾 / 门禁');syncKeys();
          for (let p of [0,1]) add({...asText('确认电压'),p,explicit:true},1,true);
          selectP(-1);go(1);
        """)
        for row in self.js("""
          return [...list.querySelectorAll('article')].map(a=>{
            const b=a.querySelector('.check');
            return [a.innerText,b.ariaLabel,b.role,b.ariaChecked,b.offsetWidth,b.offsetHeight];
          });
        """):
            self.assertIn("门禁", row[0])
            self.assertIn("确认电压", row[1])
            self.assertIn("门禁", row[1])
            self.assertEqual(row[2:4], ["checkbox", "false"])
            self.assertGreaterEqual(min(row[4:]), 28)
        self.assertEqual(self.js("""
          click('#list article[data-id="2"] .check');
          const b=el('#list article[data-id="2"] .check');
          return [items.map(x=>x.done),b.ariaChecked,el('#toast').innerText.includes('青禾')];
        """), [[True, False], "true", True])
        self.assertEqual(self.js("""
          click('#toast [data-act=undo-check]');return items.map(x=>x.done);
        """), [False, False])

    def test_quick_limit(self):
        self.assertTrue(self.js("""
          q.focus();input('#quick input','字'.repeat(1999));
          return el('#quickLimit')?.innerText.includes('剩余 1');
        """))
        self.assertTrue(self.js("""
          q.dispatchEvent(new CompositionEvent('compositionstart'));
          q.form.requestSubmit();
          q.dispatchEvent(new CompositionEvent('compositionend',{data:'😀'}));
          return !items.length && q.value.length===1999 && el('#quickLimit').innerText.includes('剩余 1');
        """))
        self.assertTrue(self.js("""
          input('#quick input','字'.repeat(1999)+'😀');
          return el('#quickLimit').innerText.includes('上限');
        """))
        self.assertTrue(self.js("""
          input('#quick input',q.value+'字'); q.form.requestSubmit();
          return !items.length && Array.from(q.value).length===2001 && el('#quickLimit').innerText.includes('超出');
        """))
        self.js("input('#quick input','')")

    def test_native_input_overflow(self):
        self.js("q.focus();q.value='测'.repeat(1999);q.setSelectionRange(1999,1999)")
        QTest.keyClicks(self.window.view.focusProxy(), "123456")
        QTest.qWait(170)
        self.assertEqual(self.js("""
          return [q.value.length,q.value.slice(-1),el('#quickLimit').innerText.includes('未接收')];
        """), [2000, "1", True])
        self.js("q.form.requestSubmit()")
        self.assertTrue(self.flush())
        self.assertEqual(self.store.data["items"][0]["t"], "测"*1999+"1")

    def test_link_round_trip(self):
        self.assertEqual(self.js("""
          add(asText('https://example.invalid/a'),0,true);render();detail(items[0]);
          input('#edit','请更新地址');click('#update');
          return [items[0].k,items[0].src,list.innerText.includes('undefined')];
        """), ["text", "网页", False])
        self.assertEqual(self.js("""
          detail(items[0]);input('#edit','https://example.invalid/b');click('#update');
          return [items[0].k,items[0].originalText];
        """), ["link", "https://example.invalid/a"])
        self.assertEqual(self.js("""
          click('#toast [data-act=undo-edit]');return items[0].k;
        """), "text")

    def test_favorite_pin(self):
        self.js("""
          for(const t of ['资料1','资料2','资料3'])add(asText(t),2,true);
          go(2);act(items[2],'fav');
        """)
        order = "return [...list.querySelectorAll('article')].map(a=>a.dataset.id)"
        self.assertEqual(self.js(order), ["1", "3", "2"])
        self.js("input('#search input','资料')")
        self.assertEqual(self.js(order), ["1", "3", "2"])
        self.js("input('#search input','');act(items[2],'fav')")
        self.assertEqual(self.js(order), ["3", "2", "1"])

    def test_narrow_filter_and_task(self):
        width = self.js("""
          document.documentElement.dataset.reading='large';
          shelf.style.setProperty('--panel-w','336px');
          shelf.style.setProperty('--panel-h','320px');
          el('#sjSource').value='文件';el('#sjSource').dispatchEvent(new Event('change'));
          search.focus();input('#search input','双路门禁联动测试清单');
          return search.offsetWidth;
        """)
        self.assertGreaterEqual(width, 108)
        self.assertTrue(self.js("""
          origin='';search.value='';
          projects[0]='宏达电子技术开发集团深圳华南智能制造事业部 / 双路门禁联动系统评审';
          add({...asText('确认电压'),due:'周三 16:00'},1,true);
          selectP(-1);go(1);
          const tag=el('.sj-task-project'),due=el('#list .due');
          const visible=tag.scrollWidth<=tag.clientWidth+1 && due.offsetWidth>0 &&
            tag.getBoundingClientRect().bottom<=due.getBoundingClientRect().top;
          delete document.documentElement.dataset.reading;
          return visible;
        """))

    def test_stale_link_and_task_conversion(self):
        self.assertEqual(self.js("""
          add({k:'link',t:'请更新地址'},0,true);render();
          const stale=list.innerText.includes('undefined');
          detail(items[0]);input('#edit','https://example.invalid/page');click('#update');
          act(items[0],'todo');detail(items[0]);
          input('#titleTask','读资料');click('#saveT');
          asPurpose(items[0],0);
          return [stale,items[0].k,items[0].t];
        """), [False, "link", "https://example.invalid/page"])
