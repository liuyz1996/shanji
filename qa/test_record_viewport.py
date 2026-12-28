"""Regression coverage for long project lists, on an isolated Qt surface."""
from unittest.mock import patch

from PySide6.QtTest import QTest

from qa.surface import SurfaceHarness


class ProjectLists(SurfaceHarness):
    def setUp(self):
        super().setUp()
        self.js("""
          const date=d=>[d.getFullYear(),d.getMonth()+1,d.getDate()].join('-');
          const prior=new Date();prior.setDate(prior.getDate()-1);
          items=Array.from({length:240},(_,i)=>({
            id:i+1,k:'text',t:'第 '+(i+1)+' 条 '+(i%3===0?'核对说明与电源规格。'.repeat(6):'样品'),
            src:i%2?'邮件':'微信',time:'10:28',p:0,
            created:i<100?date(new Date()):date(prior)
          }));
          items.push({id:241,k:'text',p:1,src:'手动',t:'另一个项目'});
          serial=242;render();
        """)
        self.wait_for("list.querySelector('article[data-id=\"1\"]')")

    def wait_for(self, expr):
        for _ in range(80):
            if self.js("return !!(" + expr + ")"):
                return
            QTest.qWait(26)
        self.fail(expr)

    def test_fast_switch_total_and_draft(self):
        result = self.js("""
          const count=()=>+el('.sj-title .sj-total').textContent;
          const initial=[count(),list.querySelectorAll('article').length];
          q.value='门禁未发';selectP(1);const alt=[count(),q.value];
          q.value='照明未发';selectP(0);const restored=[count(),q.value];
          for (let i=0;i<4;i++) {selectP(0);selectP(1);}
          return [initial,alt,restored,project,q.value];
        """)
        self.assertEqual(result[0][0], 240)
        self.assertLess(result[0][1], 50)
        self.assertEqual(result[1:], [[1, ''], [240, '门禁未发'], 1, '照明未发'])
        QTest.qWait(150)
        self.assertEqual(self.js("return [...list.querySelectorAll('article')].map(n=>+n.dataset.id)"), [241])
        self.assertTrue(self.flush())
        self.assertEqual(len(self.store.data['items']), 241)
        self.assertEqual(self.store.data['project'], 1)

    def test_scroll_and_reveal_preserve_days_and_file_icons(self):
        self.js("""
          Object.assign(items[100],{k:'file',t:'旧版报价.xlsx',src:'文件',sub:'本地文件 · 2 KB'});
          items[0].pin=true;
          render();reveal(items[100]);
        """)
        self.wait_for("list.querySelector('[data-id=\"101\"] .attachmentIcon[data-suffix=XLSX]')")
        self.assertEqual(self.js("""
          return [el('#list .head').textContent,el('article[data-id="101"]').previousElementSibling.textContent];
        """), ['已置顶','昨天'])
        self.js("list.scrollTop=list.scrollHeight")
        self.wait_for("list.querySelector('[data-id=\"240\"]')")
        self.wait_for("list.scrollHeight-list.clientHeight-list.scrollTop<2")
        self.js("list.scrollTop=0")
        self.wait_for("!list.querySelector('[data-id=\"240\"]')")
        self.js("reveal(items[100]);")
        self.wait_for("list.querySelector('[data-id=\"101\"] .attachmentIcon')")
        self.assertEqual(self.js("return el('article[data-id=\"101\"]').previousElementSibling.textContent"), '昨天')

    def test_search_notes_outside_first_page(self):
        count = self.js("""
          for (const [i,v] of items.entries()) {
            if (i%2) v.captureNote='型号 字样 <svg id="fake-node">';
            if (!(i%3)) v.t+=' 型号';
          }
          click('#find');input('#search input','型号');
          reveal(items[239]);
          return +el('.sj-title .sj-total').textContent;
        """)
        self.assertEqual(count, 160)
        self.wait_for("list.querySelector('[data-id=\"240\"] .sj-hit mark')")
        self.assertEqual(self.js("""
          const tail=el('article[data-id="240"]');
          return [tail.querySelector('mark').textContent,!!el('#fake-node'),tail.previousElementSibling.dataset.id];
        """), ['型号',False,'238'])
        self.js("click('#pickP');click('#projectChooser [data-to=\"1\"]')")
        self.assertEqual(self.js("""
          return [search.value, +el('.sj-title .sj-total').textContent,el('article').dataset.id];
        """), ['型号',1,'241'])

    def test_late_task_and_favorite_sections(self):
        self.js("""
          for(const [i,v] of items.entries()) {
            v.star=true; v.todo=i<70;v.done=i>49&&v.todo;
            v.later=i>=24&&i<50;
          }
          go(1);reveal(items[36]);
        """)
        self.wait_for("el('.group[data-group=\"1\"] article[data-id=\"37\"] .check')")
        self.assertEqual(self.js("return [...list.querySelectorAll('.group strong')].map(n=>+n.textContent)"),
                         [24,26,20])
        self.js("click('article[data-id=\"37\"] .check')")
        self.wait_for("items[36].done")
        self.js("go(2);reveal(items[239])")
        self.wait_for("el('article[data-id=\"240\"] .bodytext')")
        self.assertEqual(self.js("""
          return [[...list.querySelectorAll('.head')].map(x=>x.textContent),+el('.sj-title .sj-total').textContent]
        """), [['收藏的待办','收藏的资料'],240])

    def test_keyboard_focus_and_recycled_rows(self):
        self.js("""
          const ranges=list.querySelectorAll('.sj-page');
          ranges[ranges.length-1].focus();
        """)
        self.wait_for("document.activeElement.closest('article')?.dataset.id>=225")
        self.js("list.scrollTop=0")
        QTest.qWait(110)
        self.assertTrue(self.js("return !!document.activeElement.closest('article')"))
        self.js("document.activeElement.blur();list.scrollTop=5000")
        self.wait_for("list.querySelector('article[data-id=\"240\"]')===null")

    def test_history_is_scoped_and_keeps_original_indices(self):
        count = self.js("""
          history=items.map((v,i)=>({t:'历史 '+i,p:i%2,time:'10:00',src:'手动',value:v}));
          go(3);
          list.scrollTop=list.scrollHeight;
          return +el('.sj-title .sj-total').textContent;
        """)
        self.assertEqual(count, 121)
        self.wait_for("el('article[data-h=\"240\"]')")
        self.assertTrue(self.js("""
          return list.querySelectorAll('article').length < 60 &&
            !list.querySelector('article[data-h="239"]') &&
            el('article[data-h="240"] p').textContent==='历史 240';
        """))
        self.js("click('article[data-h=\"240\"] button')")
        self.assertEqual(self.js("return [items[0].t,items[0].todo,history[1].t]"),['另一个项目',True,'历史 0'])

    def test_late_task_reveal_remains_in_view_after_tall_preceding_page(self):
        self.js("""
          for (const v of items) Object.assign(v, {t:'需要核实客户交期和电路设计 '.repeat(5),
            todo:true,priority:'重要',due:'明天',k:'file',original:'清单.xlsx',sub:'待办备注'});
          go(1);reveal(items[24]);
        """)
        QTest.qWait(450)
        self.assertTrue(self.js("""
          const box=list.getBoundingClientRect(), r=el('article[data-id="25"]').getBoundingClientRect();
          return r.top >= box.top - 2 && r.bottom <= box.bottom + 2;
        """))

    def test_restore_reading_position_after_edit_or_external_capture(self):
        self.js("""
          for (const v of items) v.t='项目设计图和交付资料，继续整理。'.repeat(5) + v.id;
          render();
        """)
        for pos in (1300, 2600, 4000, 5600, 7200, 9000):
            self.js(f"list.scrollTop={pos}")
            QTest.qWait(140)
        self.js("""
          const box=list.getBoundingClientRect();
          const anchor=[...list.querySelectorAll('article')].find(n=>n.getBoundingClientRect().top>=box.top);
          window.offY=anchor.getBoundingClientRect().top-box.top;
          window.offId=Number(anchor.dataset.id);
          detail(items.find(v=>v.id===offId));el('#edit').value+=' 已更新';click('#update');
        """)
        self.assert_preserved()
        self.js("""
          window.sjLibrarySaving=true;
          try{putMany([asText('模拟第二个项目的新消息')],0,1);}finally{window.sjLibrarySaving=false;}
        """)
        self.assert_preserved()
        self.assertTrue(self.js("return project===0 && items[0].p===1"))

    def assert_preserved(self):
        QTest.qWait(300)
        offset=self.js("""
          const row=list.querySelector('article[data-id="'+offId+'"]');
          return row?row.getBoundingClientRect().top-list.getBoundingClientRect().top-offY:null;
        """)
        self.assertIsNotNone(offset)
        self.assertLessEqual(abs(offset), 3)

    def test_unpin_first_visible_record_does_not_jump_to_last_page(self):
        self.js("""
          for(const v of items.slice(228,240)) v.pin=true;
          render();
          const start=el('article[data-id="234"]'), next=el('article[data-id="235"]');
          list.scrollTop += start.getBoundingClientRect().top-list.getBoundingClientRect().top+4;
          window.offId=235;
          window.offY=next.getBoundingClientRect().top-list.getBoundingClientRect().top;
          act(items[233],'fav');
        """)
        self.assertFalse(self.js('return items[233].pin'))
        self.assert_preserved()

    def test_repeated_jumps_render_visible_rows_without_duplication(self):
        for pos in (0, 0.34, 0.81, 0.99, 0.6, 0.2, 1, 0):
            self.js(f"list.scrollTop=(list.scrollHeight-list.clientHeight)*{pos}")
            QTest.qWait(180)
            self.assertTrue(self.js("""
              const r=list.getBoundingClientRect();
              const blocks=[...list.querySelectorAll('.sj-page')].filter(n=>{
                const b=n.getBoundingClientRect();
                return b.top < r.bottom-1 && b.bottom > r.top+1;
              });
              const ids=[...list.querySelectorAll('article')].map(n=>n.dataset.id);
              return ids.length < 65 && new Set(ids).size===ids.length &&
                blocks.every(n=>n.querySelector('.sj-record')) && ids.length>0;
            """),pos)

    def test_query_starts_at_first_hit_then_returns_to_visible_row(self):
        self.js("list.scrollTop=6200")
        QTest.qWait(275)
        self.js("""
          const box=list.getBoundingClientRect();
          const row=[...list.querySelectorAll('article')].find(r=>r.getBoundingClientRect().top>=box.top);
          window.offId=+row.dataset.id;
          window.offY=row.getBoundingClientRect().top-box.top;
          click('#find');
          input('#search input','第');
        """)
        self.wait_for('list.scrollTop===0')
        self.js("list.scrollTop=3800")
        QTest.qWait(200)
        self.js("input('#search input','样品')")
        self.wait_for("list.scrollTop===0 && +el('#list article').dataset.id===2")
        self.js("click('#search button:not(#searchAllProjects)')")
        self.assert_preserved()

    def pause_navigation_save(self):
        # Separate event-loop turns without relying on machine or CI speed.
        self.assertTrue(self.flush())
        self.js("""
          window.qaTimer = {start:window.setTimeout,clear:window.clearTimeout,callback:null};
          window.setTimeout=(callback,delay,...args)=>{
            if(callback===window.flushWorkspace) {
              qaTimer.callback=callback;
              return -314;
            }
            return qaTimer.start.call(window,callback,delay,...args);
          };
          window.clearTimeout=id=>{
            if(id===-314) qaTimer.callback=null;
            else qaTimer.clear.call(window,id);
          };
          window.qaSelect=p=>{click('#pickP');click('#projectChooser [data-to="'+p+'"]');};
          window.qaFire=()=>{const callback=qaTimer.callback;qaTimer.callback=null;callback();};
        """)
        self.addCleanup(self.js, """
          window.setTimeout=qaTimer.start;window.clearTimeout=qaTimer.clear;
          delete window.qaTimer;delete window.qaSelect;delete window.qaFire;
        """)

    def wait_for_store(self, condition):
        for _ in range(120):
            if condition():
                return
            QTest.qWait(20)
        self.fail('Workspace commit not observed')

    def test_existing_project_only_navigation_coalesces_and_edits_persist(self):
        self.pause_navigation_save()
        with patch.object(self.store, 'save_view', wraps=self.store.save_view) as save, \
                patch.object(self.store, 'save', wraps=self.store.save) as contents:
            for project in [1,0,1]:
                self.js(f'qaSelect({project})')
                self.assertTrue(self.js('return !!qaTimer.callback'))
                self.assertEqual(save.call_count, 0)
            self.js('qaFire()')
            self.wait_for_store(lambda:self.store.data['project']==1)
            self.assertEqual(save.call_count, 1)
            contents.assert_not_called()
            self.js("""
              qaSelect(0);
              detail(items[1]);el('#edit').value='切换后立即编辑';click('#update');
            """)
            self.wait_for_store(lambda:self.store.data['project']==0)
            self.assertEqual(self.store.data['items'][1]['t'], '切换后立即编辑')
            self.assertTrue(self.js('return qaTimer.callback===null'))

    def test_immediate_exit_after_search_flushes_latest_view(self):
        self.pause_navigation_save()
        self.js("""
          qaSelect(1);click('#find');input('#search input','另一个');
          input('#search input','');
          window.qaExitFinished=false;
          sjDesktop.exitAfterSave(1212,true).then(()=>window.qaExitFinished=true);
        """)
        self.wait_for('window.qaExitFinished')
        self.assertEqual(self.store.data['project'],1)
        self.assertTrue(self.js('return qaTimer.callback===null'))

    def test_view_write_failure_can_retry(self):
        self.pause_navigation_save()
        with patch.object(self.store, 'save_view', side_effect=OSError('expected')), self.assertLogs('shanji', 'ERROR'):
            self.js('qaSelect(1);qaFire()')
            self.wait_for("el('#toast [data-retry]')")
        self.assertEqual(self.store.data['project'],0)
        self.js("click('#toast [data-retry]')")
        self.wait_for_store(lambda:self.store.data['project']==1)
        self.assertTrue(self.js('return qaTimer.callback===null'))

    def test_new_project_and_pin_bypass_navigation_timer(self):
        self.pause_navigation_save()
        self.js("""
          click('#pickP');input('#projectChooser input','临时收纳夹');
          click('#projectChooser [data-cmd=create]');
        """)
        self.wait_for_store(lambda:len(self.store.data['projects'])==51)
        self.assertTrue(self.js('return qaTimer.callback===null'))
        self.js("click('#pickP');click('#projectChooser [data-pin=\"0\"]')")
        self.wait_for_store(lambda:0 not in self.store.data['pinnedIds'])
        self.assertTrue(self.js('return qaTimer.callback===null'))

    def test_search_does_not_reserialize_or_write_workspace(self):
        self.assertTrue(self.flush())
        value = self.js("""
          window.scopeCalls=0;window.oldStringify=JSON.stringify;
          JSON.stringify=function(v,...params) {
            if (v?.version===1 && Array.isArray(v.projects)) window.scopeCalls++;
            return oldStringify(v,...params);
          };
          click('#find');input('#search input','样品');
          input('#search input','样品2');input('#search input','');
          return search.value;
        """)
        self.assertEqual(value, '')
        QTest.qWait(240)
        self.assertEqual(self.js("JSON.stringify=oldStringify;return scopeCalls;"), 0)

    def test_late_card_under_todo_with_photo_and_missing_photo(self):
        self.js("""
          const picture = document.createElement('canvas').toDataURL('image/png');
          Object.assign(items[102],{k:'img',img:picture,src:'截图',t:'备注图片'});
          Object.assign(items[103],{k:'img',img:'',src:'截图',t:'已丢失的测试副本'});
          items.forEach(item=>item.todo=true);
          go(1);reveal(items[102]);
        """)
        self.wait_for("el('article[data-id=\"103\"] .sj-task-thumb')?.naturalWidth")
        self.assertTrue(self.js("""
          return !!el('article[data-id="104"] .attachmentIcon') &&
            el('article[data-id="104"] .sj-byline').textContent.includes('缺失');
        """))

    def test_interrupt_long_read_with_quick_capture(self):
        self.js("list.scrollTop=6000")
        QTest.qWait(240)
        self.js("""
          const box=list.getBoundingClientRect();
          const row=[...list.querySelectorAll('article')].find(r=>r.getBoundingClientRect().top>=box.top);
          window.offId=+row.dataset.id;
          window.offY=row.getBoundingClientRect().top-box.top;
          sjDesktop.importText('只添加到第二个项目');
        """)
        self.wait_for("quickActive && el('#drop [data-to=\"1\"]')")
        self.js("click('#drop [data-to=\"1\"]')")
        self.wait_for("!quickActive && project===0")
        self.assert_preserved()
        self.assertTrue(self.flush())
        self.assertEqual(self.store.data['items'][0]['p'],1)

    def test_fallback_mark_and_pending_date_across_sections(self):
        self.js("""
          items.forEach((v,i)=>{v.pin=i<82;v.t='第 '+(i+1)+' 项';});
          render();reveal(items[82]);
        """)
        self.wait_for("el('article[data-id=\"83\"]')")
        headings = self.js("""
          const row=el('article[data-id="83"]');
          return [row.closest('.sj-page').previousElementSibling.textContent,
            +el('.sj-title .sj-total').textContent];
        """)
        self.assertEqual(headings,['今天',240])

    def test_history_keyboard_and_search_restore_same_event_after_prepend(self):
        self.js("""
          history=items.map((v,i)=>({t:'工作日志 '+i+' 测试标题'.repeat(12),p:0,time:v.time,src:v.src}));
          go(3);list.querySelector('.sj-page:last-child').focus();
        """)
        self.wait_for("document.activeElement.matches('button[data-act=history]')")
        self.js("document.activeElement.blur();list.scrollTop=4800")
        QTest.qWait(245)
        self.js("""
          const box=list.getBoundingClientRect();
          const row=[...list.querySelectorAll('article[data-h]')].find(r=>r.getBoundingClientRect().top>=box.top);
          window.historyAnchor=history[+row.dataset.h];
          window.historyOffset=row.getBoundingClientRect().top-box.top;
          click('#find');input('#search input','样品');
          log('插入一条记录','手动',items[0]);
          input('#search input','');
        """)
        QTest.qWait(220)
        self.assertTrue(self.js("""
          const row=el('article[data-h="'+history.indexOf(historyAnchor)+'"]');
          return row && Math.abs(row.getBoundingClientRect().top-list.getBoundingClientRect().top-historyOffset)<3;
        """))

    def test_fast_scroll_has_text_until_controls_are_ready_and_cancels_on_switch(self):
        self.assertTrue(self.js("""
          const end=list.querySelector('.sj-page:last-child');
          return end.matches(':empty') && getComputedStyle(end).backgroundImage!=='none';
        """))
        QTest.qWait(500)
        self.assertTrue(self.js("""
          const near=list.querySelector('.sj-page[data-lines]:empty');
          return !!list.querySelector('.sj-page article') && !!near &&
            getComputedStyle(near,'::before').content.includes('第');
        """))
        self.js("render();selectP(1)")
        QTest.qWait(420)
        self.assertEqual(self.js("return [...list.querySelectorAll('article')].map(row=>+row.dataset.id)"), [241])
