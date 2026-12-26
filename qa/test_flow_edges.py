"""Regression cases discovered in a second review of the integrated desktop client."""
from unittest.mock import patch

from qa.surface import SurfaceHarness


class FlowEdges(SurfaceHarness):
    def setUp(self):
        super().setUp()
        self.js("""
          window.addSample = name => {
            const dt=new DataTransfer();
            dt.items.add(new File(['synthetic:'+name],name));
            el('#drop .lead').dispatchEvent(new DragEvent('drop',
              {dataTransfer:dt,bubbles:true,cancelable:true}));
          };
          window.sendHotkey = (target, number, options={}) => {
            const key=new KeyboardEvent('keydown',{key:String(number),code:'Digit'+number,
              altKey:true,bubbles:true,cancelable:true,...options});
            target.dispatchEvent(key);
          };
        """)

    def test_undo_cannot_remove_the_task_under_an_open_editor(self):
        self.js("""
          shelf.style.setProperty('--panel-w','860px');shelf.style.setProperty('--panel-h','764px');
          add(asText('先收下的任务'),1);
        """)
        self.assertTrue(self.flush())
        state = self.js("""
          const undo=el('#toast button:not(.doit)');
          const before=!!undo&&!el('#toast').hidden;
          detail(items[0]);input('#titleTask','修改后的任务');
          const hidden=!!undo.closest('[hidden]') || !undo.checkVisibility({visibilityProperty:true});
          undo.click();
          const during=[items.length,popup.hidden];
          click('#saveT');
          return [before,hidden,...during];
        """)
        self.assertEqual(state, [True, True, 1, False])
        self.assertTrue(self.flush())
        row, = self.store.data["items"]
        self.assertEqual(row["t"], "修改后的任务")

    def test_copying_draft_text_is_not_an_import(self):
        state = self.js("""
          const accepted=[];
          function copySelection(selector, sample) {
            input(selector,sample);
            el(selector).select();
            const event=new ClipboardEvent('copy',{
              clipboardData:new DataTransfer(),bubbles:true,cancelable:true});
            accepted.push(el(selector).dispatchEvent(event));
          }
          go(1);click('[data-new="0"]');
          copySelection('#titleTask','草稿待办');click('#dismiss');
          sjDesktop.importText('外部测试');click('#drop [data-cmd=new]');
          copySelection('#projectName','不提交的项目名称');click('#dismiss');
          click('#find');copySelection('#search input','不收录的检索词');click('#find');
          copySelection('#quick input','只在编辑框中');input('#quick input','');
          return [accepted,items.length,history.length,projects.length];
        """)
        self.assertEqual(state, [[True]*4, 0, 0, 50])
        self.assertTrue(self.flush())
        self.assertFalse(self.store.data['items'] or self.store.data['history'])

    def test_retry_remains_available_with_task_editor_open(self):
        with patch.object(self.store, "save", side_effect=OSError("simulated")), \
                self.assertLogs("shanji", "ERROR"):
            self.js("add(asText('等待再次保存'),1)")
            self.assertFalse(self.flush())
        self.js("detail(items[0]);input('#titleTask','仍然在编辑')")
        for width, height in [(356, 572), (336, 320)]:
            self.js("""
              shelf.style.setProperty('--panel-w','%dpx');shelf.style.setProperty('--panel-h','%dpx');
            """ % (width, height))
            self.assertTrue(self.js("""
              const retry=el('#toast [data-retry]');
              const r=retry.getBoundingClientRect(), notice=el('#toast').getBoundingClientRect();
              return retry.checkVisibility({visibilityProperty:true}) &&
                     retry.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)) &&
                     notice.top>=shelf.getBoundingClientRect().top &&
                     notice.bottom<=popup.getBoundingClientRect().top;
            """))
        self.js("click('#toast [data-retry]')")
        self.wait_items(1)
        self.assertEqual(self.store.data['items'][0]['t'], '等待再次保存')
        self.assertTrue(self.js("return !popup.hidden && el('#titleTask').value==='仍然在编辑'"))
        self.js("click('#saveT')")
        self.assertTrue(self.flush())
        self.assertEqual(self.store.data['items'][0]['t'], '仍然在编辑')

    def test_interrupted_editor_does_not_receive_import_undo(self):
        self.js("add(asText('进入编辑的任务'),1)")
        self.assertTrue(self.flush())
        self.js("""
          detail(items[0]);input('#titleTask','等待继续编辑');
          sjDesktop.importText('另一条资料');
          click('#drop [data-to="1"][data-mode="0"]');
        """)
        self.assertTrue(self.flush())
        self.assertEqual(self.js("""
          return [items.length, popup.hidden, el('#titleTask').value, el('#toast').hidden];
        """), [2, False, '等待继续编辑', True])
        self.js("click('#saveT')")
        self.assertTrue(self.flush())
        self.assertCountEqual([(v["t"],v["p"]) for v in self.store.data["items"]],
                              [('等待继续编辑', 0), ('另一条资料', 1)])

    def test_header_does_not_discard_task_draft_or_file_form(self):
        self.assertEqual(self.js("""
          go(1);click('[data-new="0"]');input('#titleTask','任务草稿');input('#ed','次日 8 时');
          click('#pickP');click('#pin');click('#help');
          return [el('#titleTask')?.value,el('#ed')?.value,items.length];
        """), ["任务草稿", "次日 8 时", 0])
        self.assertEqual(self.js("""
          click('#epPick'); click('#taskFind [data-to="1"]');
          const value=el('#ep').value;click('#dismiss');click('#draftGuard [data-act=draft-discard]');
          zones(null);addSample('一.txt');addSample('二.txt');
          click('#drop [data-cmd=new]');input('#projectName','留住这个项目');
          click('#popup summary');click('#popup .sj-remove');click('#pickP');
          return [value,el('#projectName')?.value,!!el('#popup .sj-undo')];
        """), ["1", "留住这个项目", True])
        self.js("click('#backPick'); click('#drop .cancel')")

    def test_missing_quick_project_does_not_submit_or_break_workspace(self):
        state = self.js("""
          pinnedIds=[0];usedIds=[0];syncKeys();
          sjDesktop.importText('保留的备注');addSample('一.txt');addSample('二.txt');
          click('#drop summary');click('#drop .sj-remove');
          sendHotkey(document.activeElement,3,{shiftKey:true});
          return [drop.hidden,quickActive,selected?.t,items.length,history.length,
                  project,!!el('#drop .sj-undo')];
        """)
        self.assertEqual(state, [False, True, "二.txt", 0, 0, 0, True])
        self.assertTrue(self.flush())
        self.assertEqual(self.store.data["items"], [])
        self.js("""
          sendHotkey(el('#drop .sj-undo'),1,{isComposing:true});
          if(!quickActive) throw Error('IME shortcut unexpectedly committed');
          sendHotkey(el('#drop .sj-undo'),1,{shiftKey:true});
        """)
        self.assertTrue(self.flush())
        row, = self.store.data["items"]
        self.assertEqual((row["p"], row["todo"], row["captureNote"]), (0, True, "保留的备注"))
        self.assertEqual(self.store.resolve(row["attachment"]).read_text(encoding="utf-8"),
                         "synthetic:二.txt")

    def test_missing_hotkey_in_empty_workspace(self):
        state = self.js("""
          pinnedIds=[];usedIds=[];projects=[];project=-1;syncKeys();go(0);
          sendHotkey(document.body,1);
          return [project,items.length,projects.length];
        """)
        self.assertEqual(state, [-1, 0, 0])

    def test_back_to_picker_keeps_original_query_after_edit(self):
        state = self.js("""
          sjDesktop.importText('封面说明');addSample('一.txt');addSample('二.txt');
          input('#drop .fsearch input','客户');click('#drop [data-cmd=new]');
          input('#projectName','另起名字');click('#popup summary');click('#popup .sj-remove');
          click('#backPick');
          const result=[el('#drop .fsearch input').value,queued?.length,selected?.t,
                        !!el('#drop [data-to="49"]'),projects.length];
          click('#drop .cancel');return result;
        """)
        self.assertEqual(state, ["客户", 1, "二.txt", True, 50])

    def test_caption_survives_replacement_of_last_file_among_text(self):
        rows = self.js("""
          sjDesktop.importText('仅随文件保存');addSample('错版.txt');sjDesktop.importText('第二句话');
          click('#drop summary');click('#drop .sj-remove');addSample('新版.txt');
          click('#drop [data-to="0"][data-mode="0"]');
          return items.map(v=>[v.t,v.captureNote??null]);
        """)
        self.assertCountEqual(rows, [["第二句话", None], ["新版.txt", "仅随文件保存"]])
        self.assertTrue(self.flush())
        self.assertEqual(sum(bool(v.get('attachment')) for v in self.store.data["items"]), 1)

    def test_long_literal_query_can_clear_and_search_again(self):
        result = self.js(r"""
          const term='[+'.repeat(35000);
          add({k:'file',t:'模拟.pdf',captureNote:'İ前置'+term+'结尾'},0,true);
          click('#find');search.value=term;render();
          const long=el('.sj-hit mark')?.textContent;
          input('#search input','');input('#search input','结尾');
          const normal=el('.sj-hit mark')?.textContent;
          return [!!long && long.startsWith('[+'),normal];
        """)
        self.assertEqual(result, [True, "结尾"])
