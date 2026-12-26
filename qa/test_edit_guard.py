"""Editor protection with generated in-memory records and an isolated workspace."""
import json

from PySide6.QtTest import QTest

from qa.surface import SurfaceHarness


class EditGuard(SurfaceHarness):
    def setUp(self):
        super().setUp()
        self.js("""
          window.editKey=(key='Escape',extra={})=>{
            const event=new KeyboardEvent('keydown',{key,bubbles:true,cancelable:true,...extra});
            (document.activeElement || document).dispatchEvent(event);
          };
          window.guardAction=action=>el('#draftGuard [data-act="draft-'+action+'"]').click();
        """)

    def test_alt_c_cannot_bypass_unsaved_changes(self):
        for task in (False, True):
            with self.subTest(task=task):
                self.js("add(asText('原文'), %d, true);detail(items[0])" % int(task))
                state = self.js("""
                  const f=el('#titleTask,#edit');f.value='未保存的改动';
                  editKey('c',{altKey:true,code:'KeyC'});
                  editKey('c',{altKey:true,code:'KeyC'});
                  const pending=!!el('#draftGuard');
                  if(pending)guardAction('continue');
                  return [pending,isOpen(),!popup.hidden,f.isConnected,f.value,items[0].t];
                """)
                self.assertEqual(state, [True, True, True, True, '未保存的改动', '原文'])
                self.js("editKey();guardAction('discard')")

    def test_clean_or_reverted_editor_closes_without_prompt(self):
        self.assertEqual(self.js("""
          add(asText('12V 原文'),0,true);
          detail(items[0]);input('#edit','修改');input('#edit','12V 原文');click('#dismiss');
          const first=[popup.hidden,!!el('#draftGuard')];
          go(1);click('[data-new="0"]');editKey();
          return [...first,popup.hidden,!!el('#draftGuard'),items.length];
        """), [True,False,True,False,1])

    def test_edited_text_preserves_first_source_across_multiple_saves(self):
        result = self.js("""
          add(asText('12V <b id="test-mark">原文</b>'),0,true);
          detail(items[0]);input('#edit','改成 5V');editKey();
          const before=[el('#draftQuestion').textContent,items[0].t];
          guardAction('save');
          detail(items[0]);input('#edit','改成 3.3V');click('#update');
          detail(items[0]);
          return [...before,el('#edit').value,el('.edit-origin').open,
            el('.edit-origin div').textContent,!!el('#test-mark')];
        """)
        old = '12V <b id="test-mark">原文</b>'
        self.assertEqual(result, ['有尚未保存的修改',old,'改成 3.3V',False,old,False])
        self.assertTrue(self.flush())
        item, = self.store.data['items']
        self.assertEqual((item['t'],item['originalText']),('改成 3.3V',old))
        self.assertNotIn('original',item)

    def test_caret_and_scroll_survive_cancel_on_the_same_node(self):
        result = self.js("""
          add(asText('旧值'),0,true);detail(items[0]);
          const field=el('#edit');input('#edit','未完成的说明\\n'.repeat(75));
          field.focus();field.setSelectionRange(2,7,'backward');field.scrollTop=37;
          const old=field.scrollTop;click('#dismiss');
          const first=document.activeElement.dataset.act;
          editKey('Tab');const next=document.activeElement.dataset.act;
          editKey();return [first,next,old===field.scrollTop,field===el('#edit'),
            field===document.activeElement,field.selectionStart,field.selectionEnd,field.selectionDirection,
            !popup.hidden,!el('#draftGuard')];
        """)
        self.assertEqual(result, ['draft-continue','draft-save',True,True,True,2,7,'backward',True,True])
        self.js("editKey();guardAction('discard')")
        self.assertTrue(self.flush())
        self.assertEqual(self.store.data['items'][0]['t'],'旧值')

    def test_each_task_field_is_tracked_without_input_events(self):
        self.js("add(asText('原来的任务'),1,true);go(1)")
        for field, value in [('titleTask','另一个标题'),('memo','核对样机'),('ew','已完成'),
                             ('ed','下周二'),('ei','重要'),('ep','1')]:
            with self.subTest(field=field):
                report = self.js("""
                  detail(items[0]);
                  const f=el('#'+%s),original=f.value;f.value=%s;
                  click('#dismiss');
                  const guarded=!!el('#draftGuard');
                  if(guarded)guardAction('continue');
                  const same=f.isConnected&&f===el('#'+f.id);
                  f.value=original;click('#dismiss');
                  return [guarded,same,popup.hidden];
                """ % (json.dumps(field),json.dumps(value)))
                self.assertEqual(report,[True,True,True])

    def test_task_chooser_and_ime_escape_do_not_drop_a_draft(self):
        self.assertEqual(self.js("""
          add(asText('任务 12V'),1,true);go(1);detail(items[0]);
          input('#memo','验证电源');input('#ed','周五');
          editKey('Escape',{isComposing:true});editKey('Escape',{keyCode:229});
          const before=[!popup.hidden,!el('#draftGuard')];
          click('#epPick');editKey();
          const nested=[!el('#taskChooser'),!popup.hidden,!el('#draftGuard')];
          click('#epPick');click('#taskChooser [data-to="1"]');
          input('#titleTask','任务 5V');el('#ei').value='重要';el('#ew').value='已完成';
          editKey();guardAction('save');
          return [...before,...nested,popup.hidden];
        """), [True]*6)
        self.assertTrue(self.flush())
        item, = self.store.data['items']
        self.assertEqual((item['memo'],item['t'],item['due'],item['priority'],item['done'],
                          item['p'],item['originalText']),('验证电源','任务 5V','周五','重要',True,1,'任务 12V'))

    def test_new_task_validation_and_save_after_dismiss(self):
        self.assertEqual(self.js("""
          go(1);click('[data-new="0"]');input('#memo','不能丢掉这段话');editKey();
          guardAction('save');
          const before=[!popup.hidden,!el('#draftGuard'),document.activeElement.id,items.length];
          input('#titleTask','安排寄样');click('#dismiss');guardAction('save');
          return [...before,popup.hidden,items.length];
        """), [True,True,'titleTask',0,True,1])
        self.assertTrue(self.flush())
        item, = self.store.data['items']
        self.assertEqual((item['t'],item['memo']),('安排寄样','不能丢掉这段话'))
        self.assertNotIn('originalText',item)

    def test_link_and_file_metadata_do_not_share_original_text(self):
        self.js("""
          add(asText('https://example.invalid'),0,true);detail(items[0]);
          input('#edit','变更说明');click('#update');
          add({k:'file',t:'样机说明.pdf',src:'文件'},1,true);detail(items[0]);
          input('#memo','保留文件名');input('#titleTask','核对 12V');click('#saveT');
        """)
        self.assertTrue(self.flush())
        file, link = self.store.data['items']
        self.assertEqual(file['memo'],'保留文件名')
        self.assertEqual(file['original'],'样机说明.pdf')
        self.assertNotIn('originalText',file)
        self.assertEqual(link['originalText'],'https://example.invalid')

    def test_delete_pending_edits_needs_explicit_confirmation(self):
        for task, field, delete in ((0,'edit','remove'),(1,'titleTask','delT')):
            with self.subTest(task=task):
                state = self.js("""
                  add(asText('原文'),%d,true);detail(items[0]);input('#%s','未保存');
                  click('#%s');const before=[items.length,!!el('#draftGuard'),!!el('[data-act=draft-save]')];
                  guardAction('continue');const title=el('#%s').value;
                  click('#%s');guardAction('discard');
                  return [...before,title,items.length,popup.hidden];
                """ % (task,field,delete,field,delete))
                self.assertEqual(state,[1,True,False,'未保存',0,True])

    def test_capture_preserves_the_confirmation_and_pending_edits(self):
        self.assertEqual(self.js("""
          go(1);click('[data-new="0"]');input('#titleTask','项目 A');input('#memo','修改过的备注');
          const field=el('#memo');field.focus();field.setSelectionRange(2,4);
          click('#dismiss');
          const pending=el('#draftGuard');sjDesktop.importText('项目 B 的来信');
          const during=[quickActive,!el('#draftGuard')];click('#drop .cancel');
          const same=pending===el('#draftGuard');editKey();
          return [...during,same,field===el('#memo'),field.value,field.selectionStart,field.selectionEnd,
            !popup.hidden,!el('#draftGuard'),items.length];
        """), [True,True,True,True,'修改过的备注',2,4,True,True,0])

    def test_existing_exit_prompt_takes_precedence(self):
        result = self.js("""
          add(asText('原文'),0,true);detail(items[0]);input('#edit','修改中');
          click('#pin');click('#quitApp');
          const before=[!el('#quitConfirm').hidden,!el('#draftGuard')];
          click('#keepEditing');click('#dismiss');
          return [...before,!popup.hidden,!!el('#draftGuard'),el('#edit').value];
        """)
        self.assertEqual(result,[True,True,True,True,'修改中'])

    def test_small_panel_guard_actions_are_reachable(self):
        self.js("""
          shelf.style.setProperty('--panel-w','336px');shelf.style.setProperty('--panel-h','320px');
          document.documentElement.dataset.reading='large';
          go(1);click('[data-new="0"]');input('#memo','留住内容');click('#dismiss');
        """)
        QTest.qWait(180)
        self.assertTrue(self.js("""
          const actions=[...popup.querySelectorAll('#draftGuard button')];
          const panel=shelf.getBoundingClientRect();
          return actions.length===3 && popup.scrollWidth<=popup.clientWidth+1 &&
            actions.every(button=>{
              const r=button.getBoundingClientRect();
              return r.width>=62 && r.height>=36 && r.top>=panel.top && r.bottom<=panel.bottom &&
                button.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));
            });
        """))
        self.js("guardAction('discard');document.documentElement.dataset.reading='comfort'")

    def test_legacy_task_original_is_visible_only_in_disclosure(self):
        state = self.js("""
          add(asText('旧需求 12V'),1,true);
          const item=items[0];item.t='核实外壳';
          detail(item);
          const before=[el('#titleTask').value,!!el('.srcbox > p'),
            el('.edit-origin div').textContent,el('.edit-origin').open];
          input('#titleTask','改成 5V');click('#saveT');detail(item);
          return [...before,el('#titleTask').value,el('.edit-origin div').textContent,
            el('.srcbox').textContent.includes('12V')];
        """)
        self.assertEqual(state,['核实外壳',False,'旧需求 12V',False,'改成 5V','旧需求 12V',False])

    def test_log_browser_does_not_replace_pending_confirmation(self):
        # This harness has no file archive and no desktop log directory.
        self.assertIsNone(self.window.controls.archive)
        self.js("""
          add(asText('样机清单'),0,true);detail(items[0]);input('#edit','继续填写');
          click('#dismiss');window.savedPrompt=el('#draftGuard');click('#openLogs');
        """)
        self.assertTrue(self.js("return !!el('#logManager') && !el('#draftGuard')"))
        self.js("click('#dismiss')")
        QTest.qWait(130)
        state = self.js("""
          const restored=window.savedPrompt===el('#draftGuard');
          guardAction('continue');
          return [restored,el('#edit').value,!popup.hidden,items[0].t];
        """)
        self.assertEqual(state,[True,'继续填写',True,'样机清单'])

    def test_write_uses_current_value_only_after_confirmation(self):
        state = self.js("""
          add(asText('旧内容'),0,true);detail(items[0]);input('#edit','更新版本');
          const previous=paper.value;
          click('#write');
          const before=[!!el('#draftGuard'),!popup.hidden,paper.value===previous];
          guardAction('save');
          return [...before,popup.hidden,items[0].t,paper.value.endsWith('更新版本')];
        """)
        self.assertEqual(state,[True,True,True,True,'更新版本',True])

    def test_zoom_escape_only_closes_image_then_restores_pending_edit(self):
        self.js("""
          add(asText('保留草稿'),0,true);detail(items[0]);input('#edit','12V 校对');
          const image=document.createElement('canvas');image.width=28;image.height=16;
          const body=image.toDataURL('image/png').split(',')[1];
          sjDesktop.importClipboard({kind:'image',value:{data:body,name:'测试.png',mime:'image/png'}});
        """)
        for _ in range(100):
            if self.js("return !!el('#drop .sj-thumbnail:not(:disabled)')"):
                break
            QTest.qWait(25)
        self.js("click('#drop .sj-thumbnail')")
        self.assertTrue(self.js("return !!el('#drop .sj-zoom')"))
        state = self.js("""
          editKey();
          const before=[!el('.sj-zoom'),quickActive,!el('#draftGuard')];
          editKey();
          return [...before,el('#edit').value,!popup.hidden,!quickActive];
        """)
        self.assertEqual(state,[True,True,True,'12V 校对',True,True])
        self.js("editKey();guardAction('discard')")
