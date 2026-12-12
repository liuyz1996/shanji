"""Search and move regressions on the isolated desktop test workspace."""
from PySide6.QtTest import QTest

from qa.surface import SurfaceHarness


class Navigation(SurfaceHarness):
    def test_expand_search_and_switch_back_without_retyping(self):
        result = self.js("""
          for (const p of [0,1]) {
            add({...asText('验收-QA-'+p), src:'邮件', p, explicit:true},0,true);
          }
          add({...asText('验收-QA-其他'), src:'网页', p:1, explicit:true},0,true);
          origin='邮件'; render();
          click('#find'); input('#search input','验收-QA');
          const snapshot=()=>[project,search.value,origin,search.placeholder,
                             list.querySelectorAll('[data-id]').length];
          const local=snapshot();
          click('#searchAllProjects');
          const global=snapshot();
          const expandHidden=el('#searchAllProjects').hidden;
          click('#pickP'); click('#projectChooser [data-to="1"]');
          return [local,global,expandHidden,snapshot(),el('#searchAllProjects').hidden];
        """)
        self.assertEqual(result, [
            [0, "验收-QA", "邮件", "搜索当前项目", 1],
            [-1, "验收-QA", "邮件", "搜索全部项目", 2],
            True, [1, "验收-QA", "邮件", "搜索当前项目", 1], False,
        ])

    def test_switch_to_overview_from_empty_results(self):
        result = self.js("""
          add({...asText('仅在别处'), p:1, explicit:true},0,true);
          click('#find'); input('#search input','仅在别处');
          const empty=!!el('#blank');
          click('#pickP');click('#projectChooser [data-cmd="overview"]');
          return [empty,project,search.value,list.querySelectorAll('[data-id]').length];
        """)
        self.assertEqual(result, [True, -1, "仅在别处", 1])

    def test_move_undo_changes_only_project_and_persists(self):
        result = self.js("""
          add({...asText('模拟资料'), p:-2, explicit:true},2,true);
          selectP(-1); go(0);
          click('[data-act="project"]');click('#projectChooser [data-to="1"]');
          return [items[0].p,items[0].star,el('#toast button').textContent];
        """)
        self.assertEqual(result, [1, True, "撤销"])
        self.wait_project(1)
        self.js("click('#toast button')")
        self.wait_project(-2)
        data = self.store.data
        self.assertTrue(data["items"][0]["star"])
        self.assertEqual(len(data["items"]), 1)
        self.assertEqual(data["history"][0]["src"], "撤销移动 · 未分类")
        self.assertEqual(data["history"][1]["p"], 1)

    def wait_project(self, expected):
        for _ in range(150):
            QTest.qWait(20)
            data = self.store.data
            if data and data["items"] and data["items"][0]["p"] == expected:
                return
        self.fail("未保存目标项目")

    def test_move_undo_survives_delayed_import_feedback(self):
        self.js("""
          sjDesktop.importText('快速移动测试');
          click('#drop [data-to="0"][data-mode="0"]');
          click('[data-act="options"]');click('[data-option="project"]');
          click('#projectChooser [data-to="1"]');
        """)
        self.wait_project(1)
        QTest.qWait(120)
        self.assertEqual(self.js("return el('#toast').firstChild.textContent"), "已归入项目02")
        self.js("click('#toast button')")
        self.wait_project(0)
        self.assertEqual(len(self.store.data["items"]), 1)

    def test_similar_long_names_show_suffix_in_import_picker(self):
        result = self.js("""
          const prefix='测试资料归档与业务交付联合项目设计验收';
          projects[0]=prefix+'甲组';projects[1]=prefix+'乙组';
          render();
          const fullTitle=el('#pickP').title.endsWith(projects[0]);
          sjDesktop.importText('模拟文字');
          const ids=[0,1];
          const hits=ids.map(id=>{
            const button=el('#drop [data-to="'+id+'"][data-mode="0"]');
            const text=button.querySelector('span');
            const r=document.createRange();
            r.setStart(text.firstChild,text.textContent.length-2);
            r.setEnd(text.firstChild,text.textContent.length);
            const suffix=r.getBoundingClientRect(), target=button.getBoundingClientRect();
            return [suffix.left>=target.left, suffix.right<=target.right+1,
                    suffix.bottom<=target.bottom+1,
                    button.contains(document.elementFromPoint(
                      suffix.left+suffix.width/2,suffix.top+suffix.height/2))];
          });
          return [fullTitle,hits];
        """)
        self.assertEqual(result, [True, [[True] * 4, [True] * 4]])
