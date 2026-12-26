"""Search and triage in an isolated, transparent desktop with synthetic records."""
from unittest.mock import patch

from PySide6.QtTest import QSignalSpy, QTest

from qa.surface import SurfaceHarness
from shanji.desktop.window import Desktop
from shanji.storage.workspace import Workspace


class Discovery(SurfaceHarness):
    def test_note_matches_obey_source_project_and_order(self):
        result = self.js("""
          const captureNote='请改成蓝底-Blue';
          function addRow(t, p, src) {
            add({k:'file', t, p, src, captureNote, explicit:true}, 0, true);
          }
          addRow('蓝底-blue.pdf',0,'邮件'); addRow('校样.pdf',1,'邮件');
          addRow('不应出现.pdf',0,'网页'); origin='邮件';render();
          click('#find');input('#search input','蓝底-bLUE');
          const snapshot=()=>[project,origin,search.value,
            [...list.querySelectorAll('article')].map(n=>+n.dataset.id),
            [...list.querySelectorAll('button.sj-hit mark')].map(n=>n.textContent)];
          const local=snapshot();click('#searchAllProjects');const all=snapshot();
          click('#pickP');click('#projectChooser [data-to="1"]');const single=snapshot();
          input('#search input','');
          return [local,all,single,list.querySelectorAll('.sj-hit').length];
        """)
        self.assertEqual(result, [
            [0, "邮件", "蓝底-bLUE", [1], ["蓝底-Blue"]],
            [-1, "邮件", "蓝底-bLUE", [2, 1], ["蓝底-Blue", "蓝底-Blue"]],
            [1, "邮件", "蓝底-bLUE", [2], ["蓝底-Blue"]], 0,
        ])

    def test_reopened_note_is_literal_visible_and_private(self):
        self.js("""
          add({k:'file',t:'样本.pdf',captureNote:'前'.repeat(600)+
            '<i id="qaInjected">secret-591</i>.*[结尾]'},0,true);
          render();
        """)
        self.assertTrue(self.flush())
        store = Workspace(self.store.folder)
        self.addCleanup(store.close)
        other = Desktop(smoke=True, store=store)
        self.addCleanup(other.deleteLater)
        self.addCleanup(other.hide)
        self.assertTrue(QSignalSpy(other.loaded).wait(15000))
        with patch.object(self, "window", other), self.assertLogs("shanji", "DEBUG") as events:
            result = self.js("""
              click('#find'); input('#search input','SECRET-591');
              const mark=el('.sj-hit mark').getBoundingClientRect();
              const row=el('.sj-hit').getBoundingClientRect();
              const visible=mark.width>0 && mark.left>=row.left && mark.right<=row.right;
              input('#search input','.*[结尾]');
              const matched=el('.sj-hit mark').textContent;
              click('.sj-hit');
              return [visible, matched, !popup.hidden, !el('#qaInjected'),
                      popup.textContent.includes(items[0].captureNote)];
            """)
            self.assertTrue(self.flush())
        self.assertEqual(result, [True, ".*[结尾]", True, True, True])
        self.assertNotIn("secret-591", "\n".join(events.output).lower())

    def test_mixed_inbox_routes_and_undoes_without_changing_content(self):
        result = self.js("""
          const empty=el('#inboxEntry').hidden;
          add({k:'file',t:'平面图.pdf',p:-2,explicit:true},0,true);
          add({...asText('确认时间'),p:-2,explicit:true,star:true,
               captureNote:'蓝底',priority:'重要',due:'明天下午'},1,true);
          add(asText('已有归属'),0,true);render();
          click('#inboxEntry');
          return [empty,el('.sj-badge').textContent,
                  [...popup.querySelectorAll('.sj-route')].map(n=>n.dataset.id)];
        """)
        self.assertEqual(result, [True, '2', ['2', '1']])
        self.assertTrue(self.flush())
        before = self.store.data['items']
        self.js("""
          click('.sj-route[data-id="2"]'); click('#projectChooser [data-to="1"]');
        """)
        self.assertTrue(self.flush())
        moved = self.store.data['items']
        self.assertEqual(moved, [before[0], dict(before[1], p=1), before[2]])
        self.assertEqual(self.js("return el('.sj-badge').textContent"), '1')
        self.js("click('#toast button')")
        self.assertTrue(self.flush())
        self.assertEqual(self.store.data['items'], before)
        self.assertEqual(self.js("return el('.sj-badge').textContent"), '2')
        self.js("""
          for (let i=0;i<2;i++) {
            click('#inboxEntry');click('#popup .sj-route');click('#projectChooser [data-to="0"]');
          }
        """)
        self.assertTrue(self.js("return el('#inboxEntry').hidden"))

    def test_inbox_cannot_replace_an_editor_or_reassign_on_cancel(self):
        self.js("""
          add({...asText('待整理'),p:-2,explicit:true},0,true);
          shelf.style.setProperty('--panel-w','860px');
          go(1);click('#list [data-new="0"]');input('#titleTask','未提交的待办');
          click('#inboxEntry');
        """)
        self.assertEqual(self.js("return [popup.hidden,el('#titleTask')?.value]"), [False, '未提交的待办'])
        self.js("""
          click('#dismiss');click('#draftGuard [data-act=draft-discard]');
          click('#inboxEntry');click('#popup .sj-route');click('#dismiss');
        """)
        self.assertEqual(self.js("return [items[0].p,el('.sj-badge').textContent]"), [-2, '1'])

    def test_small_window_large_count_has_reachable_targets(self):
        self.js("""
          shelf.style.setProperty('--panel-w','336px');
          shelf.style.setProperty('--panel-h','320px');
          projects[0]='长项目名'.repeat(8);
          for (let i=0;i<101;i++) add({...asText('材料'+i),p:-2,explicit:true},0,true);
          render();
        """)
        QTest.qWait(150)
        result = self.js("""
          const bounds=shelf.getBoundingClientRect(), entry=el('#inboxEntry');
          const hit=['#pickP','#inboxEntry','#find','#windowPin','#pin','#hide'].every(id=>{
            const node=el(id),r=node.getBoundingClientRect();
            return r.width>0 && r.left>=bounds.left && r.right<=bounds.right &&
              node.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));
          });
          return [entry.querySelector('.sj-badge').textContent,entry.getAttribute('aria-label'),hit];
        """)
        self.assertEqual(result[0], '99+')
        self.assertIn('101', result[1])
        self.assertTrue(result[2])
        self.js("click('#inboxEntry')")
        QTest.qWait(100)
        self.assertTrue(self.js("""
          const routes=popup.querySelectorAll('.sj-route');
          const last=routes[routes.length-1];
          last.scrollIntoView({block:'nearest'});
          const r=last.getBoundingClientRect();
          return routes.length===101 && popup.scrollWidth<=popup.clientWidth+1 &&
                 last.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));
        """))
