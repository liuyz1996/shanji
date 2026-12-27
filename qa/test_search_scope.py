"""Check scoped record and history search in a synthetic Windows workspace."""

from PySide6.QtTest import QTest

from qa.surface import SurfaceHarness


class SearchScope(SurfaceHarness):
    def setUp(self):
        super().setUp()
        self.js("""
          items=['12V 资料','12V 待办','12V 收藏资料','图纸.png','报价.xls','已提交','12V 外部','12V 外部待办']
            .map((t,i)=>({id:i+1,p:i>=6?1:0,k:'text',t,src:i===1||i===7?'微信':'邮件',time:'12:30',
              todo:[1,4,5,7].includes(i),star:[2,3,4,6].includes(i),done:i===5}));
          Object.assign(items[3],{k:'img',captureNote:'核对 12v 图纸'});
          Object.assign(items[4],{k:'file',captureNote:'核对 12v 报价'});
          items[5].original='先前 12V 标题';
          serial=20;
          history=[
            {t:'旧报价 12V',src:'更新',p:0,origin:'邮件',time:'11:00'},
            {t:'外部报价 12V',src:'更新',p:1,origin:'邮件',time:'11:01'},
            {t:'旧要求',src:'修改',p:0,origin:'微信',time:'11:02',
              value:{...items[1],t:'旧标题 5V',captureNote:'归档注释'}},
          ];
          window.scopeRows=()=>[...list.querySelectorAll('article')].map(n=>
            n.dataset.h===undefined ? +n.dataset.id : 'h'+n.dataset.h);
          window.setScopeSource=value=>{
            el('#sjSource').value=value;
            el('#sjSource').dispatchEvent(new Event('change'));
          };
          go(0);
        """)

    def test_titles_and_notes_stay_in_tab_and_project(self):
        results = self.js("""
          return [0,1,2,3].map(i=>{
            click('nav [data-tab="'+i+'"]');click('#find');input('#search input',' 12v ');
            return [scopeRows(),+el('.sj-title .sj-total').textContent,
              [...list.querySelectorAll('.sj-hit mark')].map(n=>n.textContent)];
          });
        """)
        self.assertEqual(
            results,
            [
                [[1, 3, 4], 3, ["12v"]],
                [[2, 5, 6], 3, ["12v"]],
                [[3, 4, 5], 3, ["12v", "12v"]],
                [["h0"], 1, []],
            ],
        )

    def test_all_projects_only_expands_project_filter(self):
        result = self.js("""
          go(1);setScopeSource('微信');click('#find');input('#search input','12V');
          const local=scopeRows();
          click('#searchAllProjects');
          const all=[project,tab,origin,search.value,scopeRows()];
          click('#pickP');click('#projectChooser [data-to="1"]');
          return [local,all,[project,tab,origin,search.value,scopeRows()]];
        """)
        self.assertEqual(
            result, [[2], [-1, 1, "微信", "12V", [2, 8]], [1, 1, "微信", "12V", [8]]]
        )

    def test_change_of_tab_resets_both_filters_and_history_ignores_hidden_source(self):
        result = self.js("""
          setScopeSource('微信');click('nav [data-tab="2"]');
          const before=[origin,el('#sjSource').value,el('#origin').value,scopeRows()];
          setScopeSource('微信');click('nav [data-tab="3"]');
          const entry=[origin,scopeRows()];
          click('#find');input('#search input','12V');
          const queried=[!el('#sjSource').getClientRects().length,el('#origin').closest('label').hidden,scopeRows()];
          click('#searchAllProjects');
          const all=scopeRows();input('#search input','');setScopeSource('微信');
          return [before,entry,queried,all,origin,scopeRows()];
        """)
        self.assertEqual(
            result,
            [
                ["", "", "", [5, 3, 4]],
                ["", ["h0", "h2"]],
                [True, True, ["h0"]],
                ["h0", "h1"],
                "",
                ["h0", "h1", "h2"],
            ],
        )

    def test_history_search_uses_archived_copy_and_original_index(self):
        result = self.js("""
          go(3);click('#find');input('#search input','旧标题');
          const title=scopeRows();input('#search input','归档注释');
          const notes=scopeRows();input('#search input','12V 待办');
          const noMatch=[scopeRows(),!!el('#blank .sj-reset-filter')];
          input('#search input','5v');
          el('article[data-h="2"] p')?.click();
          return [title,notes,noMatch,!popup.hidden&&popup.textContent.includes('旧标题 5V')];
        """)
        self.assertEqual(result, [["h2"], ["h2"], [[], True], True])

    def test_editable_note_matches_are_literal_and_scoped_to_the_snapshot(self):
        result = self.js("""
          items[3].memo='共享图纸 <svg id="qaMarker">';
          items[4].memo='共享报价';
          history[2].value.memo='历史图纸 <svg id="qaMarker">';
          click('#find');input('#search input','共享');
          const images=[scopeRows(), el('.sj-hit mark')?.textContent,!!el('#qaMarker')];
          input('#search input','12v');
          const captured=el('article[data-id="4"] .sj-hit mark')?.textContent;
          go(1);click('#find');input('#search input','共享');
          const tasks=scopeRows();
          go(3);click('#find');input('#search input','历史图纸');
          el('article[data-h="2"] p')?.click();
          return [images,captured,tasks,scopeRows(),popup.textContent.includes('历史图纸'),
            popup.textContent.includes('归档注释'),!!el('#qaMarker')];
        """)
        self.assertEqual(
            result, [[[4], "共享", False], "12v", [5], ["h2"], True, True, False]
        )

    def test_search_by_old_wording_shows_why_matched_but_not_future_snapshots(self):
        result = self.js("""
          items=[{id:12,k:'text',src:'手动',t:'最终要求 3.3V',originalText:'原要求 5V',p:0}];
          history=[{p:0,src:'保存修改',time:'11:00',t:'最终要求 3.3V',value:{...items[0]}},
            {p:0,src:'收取',time:'10:00',t:'原要求 5V',value:{...items[0],t:'原要求 5V'}}];
          render();click('#find');input('#search input','5V');
          const marked=el('.sj-hit').innerText.includes('原文');click('.sj-hit');
          const open=el('.edit-origin').open;click('#dismiss');
          go(3);click('#find');input('#search input','5V');
          return [marked,open,scopeRows()];
        """)
        self.assertEqual(result, [True, True, ["h1"]])

    def test_filtered_history_pages_address_real_snapshot(self):
        result = self.js("""
          history=Array.from({length:250},(_,i)=>({t:(i%2?'旧记录 ':'无关 ')+i,p:i%3?0:1,time:'10:00',src:'更新'}));
          go(3);click('#find');input('#search input','旧记录');
          list.scrollTop=list.scrollHeight;
          return [+el('.sj-title .sj-total').textContent,list.querySelectorAll('article').length];
        """)
        self.assertEqual(result[0], 83)
        self.assertLess(result[1], 50)
        for _ in range(80):
            if self.js("""return !!el('article[data-h="247"] button')"""):
                break
            QTest.qWait(25)
        self.assertEqual(
            self.js("""
          click('article[data-h="247"] button');
          return [items[0].t,items[0].todo,items[0].p];
        """),
            ["旧记录 247", True, 0],
        )
