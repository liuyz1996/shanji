"""Independent manager reading positions and project accents in an isolated Qt window."""

from PySide6.QtTest import QTest

from qa.surface import SurfaceHarness


class ViewParity(SurfaceHarness):
    def setUp(self):
        super().setUp()
        self.window.dock.tab.setWindowOpacity(0)
        self.switch(False)
        self.js("""
          projects=['宏达科技 / 门禁','青禾电器 / 智能照明','恒大电子 / 门锁主板',
                    '宏达科技 / 商务','恒大电子 / 商务','北辰 / 报价'];
          pinnedIds=[0,1,2];usedIds=[3,4,5];syncKeys();
          items=Array.from({length:370},(_,i)=>({
            id:i+1,k:'text',t:(i%2?'电源样品':'控制板驱动'.repeat(i%8+1))+' 编号 '+i,
            src:i%2?'邮件':'微信',time:'10:28',p:i>=270?1:0,todo:i>=180&&i<270,
            star:i%3===0,created:'2026-12-01'
          }));
          serial=371;selectP(0);go(0);list.scrollTop=0;el('#toast').hidden=true;
          window.visibleAnchor=()=>{
            const box=list.getBoundingClientRect();
            const row=[...list.querySelectorAll('article')].find(row=>{
              const r=row.getBoundingClientRect();return r.top>=box.top&&r.top<box.bottom;
            });
            return row?[row.dataset.id,row.getBoundingClientRect().top-box.top]:null;
          };
        """)
        QTest.qWait(100)

    def switch(self, large):
        if self.js("return document.body.classList.contains('library-mode')") == large:
            return
        self.js("click('#sjSwitch')" if large else "click('#hide')")
        for _ in range(120):
            if (
                self.js("return document.body.classList.contains('library-mode')")
                == large
            ):
                QTest.qWait(290)
                return
            QTest.qWait(25)
        self.fail("View change timed out")

    def position(self, px):
        self.js(f"list.scrollTop={px}")
        QTest.qWait(310)
        mark = self.js("return visibleAnchor()")
        self.assertIsNotNone(mark)
        return mark

    def assert_anchor(self, mark):
        QTest.qWait(240)
        offset = self.js(
            """
          const row=el('article[data-id="%s"]');
          return row?row.getBoundingClientRect().top-list.getBoundingClientRect().top:null;
        """
            % mark[0]
        )
        self.assertIsNotNone(offset, (mark, self.js("return visibleAnchor()")))
        self.assertLessEqual(
            abs(offset - mark[1]), 3, (mark, self.js("return visibleAnchor()"))
        )

    def test_color_follows_customer_across_pins_header_picker_and_tasks(self):
        self.switch(True)
        result = self.js("""
          const tone=s=>el(s)?getComputedStyle(el(s)).backgroundColor:null;
          const rail=i=>getComputedStyle(el('.sj-folder[data-project="'+i+'"] svg')).color;
          const initial=rail(0);
          pinnedIds=[2,3,0];syncKeys();render();
          const again=rail(0),related=rail(3),other=rail(2),title=tone('#pickP .dot');
          go(1);const task=tone('#list .tag [data-act=project] .dot');
          click('#pickP');
          const chooser=tone('#projectChooser [data-pid="0"] .dot');
          click('#dismiss');
          sjDesktop.importText('测试归类');
          const quick=tone('#drop [data-pid="0"] .dot');
          click('#drop .cancel');
          const api=window.sjProjectColor?.(0);
          return [initial,again,related,title,task,chooser,quick,other,api];
        """)
        self.assertEqual(result[:7], [result[0]] * 7)
        self.assertNotEqual(result[0], result[7])
        self.assertRegex(result[8], r"^#[a-fA-F0-9]{6}$")

    def test_hierarchy_added_after_fifty_projects_keeps_parent_color(self):
        result = self.js("""
          const before=window.sjProjectColor(0);
          while (projects.length<50) projects.push('模拟客户 '+projects.length);
          projects.push('宏达科技 › 商务 › 样机','青禾电器 / 量产');
          syncKeys();selectP(50);
          const header=getComputedStyle(el('#pickP .dot')).backgroundColor;
          const palette=document.createElement('i');
          palette.style.backgroundColor=before;
          return [window.sjProjectColor(50)===before,window.sjProjectColor(1)===window.sjProjectColor(51),
            header===palette.style.backgroundColor, window.sjProjectColor(-2),window.sjProjectColor(52)];
        """)
        self.assertEqual(result, [True, True, True, "#9aa7b7", "#9aa7b7"])

    def test_same_list_two_windows_preserve_different_anchors(self):
        small = self.position(8300)
        self.switch(True)
        big = self.position(2200)
        self.switch(False)
        self.assert_anchor(small)
        self.switch(True)
        self.assert_anchor(big)

    def test_projects_and_tabs_restore_within_their_own_manager(self):
        self.switch(True)
        first = self.position(6200)
        self.js("""click('#libraryRail [data-project="1"]')""")
        second = self.position(2900)
        self.js("""click('#libraryRail [data-project="0"]')""")
        self.assert_anchor(first)
        self.js("""click('nav [data-tab="1"]')""")
        task = self.position(3100)
        self.js("""click('nav [data-tab="0"]')""")
        self.assert_anchor(first)
        self.js("""click('#libraryRail [data-project="1"]')""")
        self.assert_anchor(second)
        self.js(
            """click('#libraryRail [data-project="0"]');click('nav [data-tab="1"]')"""
        )
        self.assert_anchor(task)

    def test_search_and_capture_do_not_replace_either_reading_position(self):
        small = self.position(7450)
        self.switch(True)
        big = self.position(1720)
        self.js("click('#find');input('#search input','电源样品')")
        self.assertEqual(self.js("return list.scrollTop"), 0)
        hit = self.position(1120)
        self.switch(False)
        self.js("input('#search input','')")
        self.assert_anchor(small)
        self.js("sjDesktop.importText('另外一个项目的新资料')")
        self.js("""click('#drop [data-to="1"]')""")
        self.assert_anchor(small)
        self.switch(True)
        self.assert_anchor(big)
        self.js("input('#search input','电源样品')")
        self.assertEqual(self.js("return list.scrollTop"), 0)
        self.assertNotEqual(big[0], hit[0])

    def test_project_picker_preserves_position_for_the_same_filter_only(self):
        self.js("click('#find');input('#search input','编号')")
        first = self.position(4800)
        self.js("""click('#pickP');click('#projectChooser [data-to="1"]')""")
        second = self.position(1700)
        self.js("""click('#pickP');click('#projectChooser [data-to="0"]')""")
        self.assert_anchor(first)
        self.js("""click('#pickP');click('#projectChooser [data-to="1"]')""")
        self.assert_anchor(second)
        self.js(
            """input('#search input','控制板');click('#pickP');click('#projectChooser [data-to="0"]')"""
        )
        self.assertEqual(
            self.js("return [project,search.value,list.scrollTop]"), [0, "控制板", 0]
        )

    def test_search_results_keep_each_window_independent(self):
        self.js("click('#find');input('#search input','编号')")
        small = self.position(2600)
        self.switch(True)
        big = self.position(5500)
        self.switch(False)
        self.assert_anchor(small)
        self.switch(True)
        self.assert_anchor(big)

    def test_receiving_an_item_does_not_replace_the_destination_position(self):
        self.js("selectP(1)")
        other = self.position(2400)
        self.js("selectP(0)")
        current = self.position(5700)
        self.js("sjDesktop.importText('只插入目标项目，不跳过去')")
        self.js("""click('#drop [data-to="1"]')""")
        self.assert_anchor(current)
        self.js("selectP(1)")
        self.assert_anchor(other)
        self.assertEqual(self.js("return items[0].p"), 1)

    def test_inactive_window_recovers_anchor_after_setting_large_type(self):
        small = self.position(7150)
        self.switch(True)
        big = self.position(3610)
        self.js("""click('#sjType');click('#panelMenu [data-reading="large"]')""")
        try:
            self.assert_anchor(big)
            self.js("if(!menu.hidden)click('#pin')")
            self.switch(False)
            self.assert_anchor(small)
        finally:
            self.js(
                """if(menu.hidden)click('#pin');click('#panelMenu [data-reading="comfort"]')"""
            )
            QTest.qWait(180)
            self.js("if(!menu.hidden)click('#pin')")

    def test_capture_pauses_standalone_record_fields(self):
        self.js("""
          dialog('关联记录','<div id="recordFields"><textarea id="qaDraft">未保存备注</textarea></div>');
          el('#qaDraft').focus();sjDesktop.importText('临时收取');
        """)
        self.assertTrue(self.js("return quickActive && popup.hidden && !drop.hidden"))
        self.js("click('#drop .cancel')")
        QTest.qWait(180)
        self.assertTrue(
            self.js("""
          return !popup.hidden && document.activeElement===el('#qaDraft') &&
            el('#qaDraft').value==='未保存备注';
        """)
        )

    def test_short_list_restores_after_changed_row_heights(self):
        self.js("items=items.slice(0,15);render()")
        small = self.position(400)
        self.switch(True)
        self.js("items[1].t='改长的多行标题。'.repeat(13);render()")
        self.switch(False)
        self.assert_anchor(small)
