"""Regression checks for project identity, keyboard focus and modal isolation."""
import json

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from qa.surface import SurfaceHarness


class ProjectIntent(SurfaceHarness):
    def setUp(self):
        super().setUp()
        self.js("""
          projects=['HD-01','HD01','模拟项目'];pinnedIds=[0,1,2];usedIds=[];
          syncKeys();selectP(2);go(0);
          window.routeKey=(field,key,extra={})=>el(field).dispatchEvent(
            new KeyboardEvent('keydown',{key,bubbles:true,cancelable:true,...extra}));
        """)

    def test_exact_identity_across_surfaces(self):
        for names in [('HD-01','HD01'),('HX20','HX_20'),('P 18','P18'),('Y·31','Y31')]:
            for surface in ('move','switch','quick'):
                with self.subTest(names=names, surface=surface):
                    value=self.js("""
                      projects=%s;syncKeys();items=[];history=[];selectP(2);go(0);
                      const surface='%s',quick=surface==='quick';
                      if (surface==='move') {
                        q.value='资料';el('#quick').requestSubmit();
                        click('#list [data-act=options]');click('#popup [data-option=project]');
                      } else if(quick) sjDesktop.importText('消息');
                      else click('#pickP');
                      const selector=quick?'#drop':'#projectChooser';
                      const field=selector+' .fsearch input';
                      input(field,projects[1]);
                      const focused=el(selector+' .frow.focus')?.dataset.pid;
                      routeKey(field,'Enter');
                      return [focused,project,items[0]?.p??null];
                    """%(json.dumps([*names,'模拟项目']),surface))
                    self.assertTrue(self.flush())
                    target = self.store.data['project'] if surface=='switch' else self.store.data['items'][0]['p']
                    self.assertEqual([value[0], target], ['1', 1])

    def test_joined_customer_path_outranks_flat_partial_hit_in_every_picker(self):
        for source in ("switch", "move", "quick"):
            with self.subTest(source=source):
                result = self.js("""
                  const surface='%s';
                  projects=['宏达商务机','宏达科技 / 商务','其他项目'];
                  items=[];history=[];syncKeys();selectP(2);go(0);
                  if (surface==='move') {
                    q.value='报价';el('#quick').requestSubmit();
                    click('#list [data-act=options]');click('#popup [data-option=project]');
                  } else if (surface==='quick') sjDesktop.importText('报价');
                  else click('#pickP');
                  const prefix=surface==='quick'?'#drop':'#projectChooser';
                  const field=prefix+' .fsearch input';
                  input(field,'宏达商务');
                  const first=el(prefix+' .frow')?.dataset.pid;
                  const chosen=el(prefix+' .frow.focus')?.dataset.pid;
                  routeKey(field,'Enter');
                  const next=surface==='switch'?project:items[0]?.p;
                  if (!popup.hidden) click('#dismiss');
                  if (!drop.hidden) click('#drop .cancel');
                  return [first,chosen,next,projects.length];
                """ % source)
                self.assertTrue(self.flush())
                self.assertEqual(result, ['1', '1', 1, 3])
                data = self.store.data
                self.assertEqual(data['project'] if source == 'switch' else data['items'][0]['p'], 1)

    def test_shortcut_preserves_mode_after_tab(self):
        for purpose in (0,1,2):
            for focus in ('input','.fpin','[data-purpose="2"]'):
                with self.subTest(purpose=purpose, focus=focus):
                    self.js("""
                      sjDesktop.importText('资料'+items.length);
                      click('#drop [data-purpose="%d"]');
                      const target='#drop '+('%s'==='input'?'.fsearch input':'%s');
                      el(target).focus();
                      const key=String(%d+1);
                      routeKey(target,key,{altKey:true,code:'Digit'+key});
                    """%(purpose,focus,focus,purpose))
                    self.assertTrue(self.flush())
                    row=self.store.data['items'][0]
                    self.assertEqual([row['p'],bool(row.get('star')),bool(row.get('todo'))],
                                     [purpose,purpose==2,purpose==1])

    def test_picker_never_submits_background_draft(self):
        self.js("input('#quick input','未提交');click('#pickP')")
        QTest.qWait(140)
        for _ in range(6):
            QTest.keyClick(self.window.view.focusProxy(), Qt.Key_Tab,Qt.ShiftModifier)
            QTest.qWait(25)
            self.assertTrue(self.js("return popup.contains(document.activeElement)"))
        self.js("el('#quick').requestSubmit()")
        self.assertTrue(self.flush())
        self.assertEqual(self.js("return [q.value,items.length,popup.hidden]"),['未提交',0,False])

    def test_steady_search_header(self):
        self.js("click('#pickP')")
        y=[]
        for query in ('','HD','HD01','nobody',''):
            self.js("input('#projectChooser input',%s)" % json.dumps(query))
            QTest.qWait(120)
            y.append(self.js("return el('#projectChooser input').getBoundingClientRect().top"))
        self.assertLessEqual(max(y)-min(y),2,y)

    def test_candidate_semantics(self):
        for quick in (False,True):
            self.assertTrue(self.js("""
              const quick=%s;
              if(quick)sjDesktop.importText('消息');else click('#pickP');
              const prefix=quick?'#drop':'#projectChooser';
              const field=prefix+' .fsearch input';
              input(field,'HD');routeKey(field,'ArrowDown');
              const selected=el(prefix+' .focus');
              const active=document.getElementById(el(field).getAttribute('aria-activedescendant'));
              const result=selected && active && selected.contains(active);
              if(quick)click('#drop .cancel');else click('#dismiss');
              return !!result;
            """ % json.dumps(quick)))

    def test_editor_and_receipt_use_matching_destination(self):
        self.js("""
          add(asText('电源'),0,true);render();detail(items[0]);click('#epPick');
          input('#taskFind input','HD01');routeKey('#taskFind input','Enter');
          click('#update');
        """)
        self.assertTrue(self.flush())
        self.assertEqual(self.store.data['items'][0]['p'],1)
        self.js("putMany([asText('另一条')],0,2)")
        self.assertTrue(self.flush())
        self.js("""
          click('#toast .doit');input('#projectChooser input','HD01');
          routeKey('#projectChooser input','Enter');
        """)
        self.assertTrue(self.flush())
        self.assertEqual([(item['t'],item['p']) for item in self.store.data['items']],
                         [('另一条',1),('电源',1)])

    def test_exact_on_later_page_and_reversed_spaces(self):
        self.assertEqual(self.js("""
          projects=['H-D01','HD-01','HD0-1','H_D01','HD_01','HD0_1','HD01','P18','P 18'];
          click('#pickP');const field='#projectChooser input';
          input(field,'HD01');const active=el('#projectChooser .focus')?.dataset.pid;
          routeKey(field,'Enter');const first=project;
          click('#pickP');input(field,'P18');routeKey(field,'Enter');
          return [active,first,project];
        """), ['6',6,7])

    def test_restore_opening_focus(self):
        self.js("el('#pickP').focus();click('#pickP')")
        QTest.qWait(100)
        QTest.keyClick(self.window.view.focusProxy(), Qt.Key_Escape)
        QTest.qWait(60)
        self.assertTrue(self.js("return popup.hidden && document.activeElement===el('#pickP')"))

    def test_ime_enter_and_modified_shortcuts_do_not_commit(self):
        self.assertTrue(self.js("""
          click('#pickP');const field='#projectChooser input';
          el(field).dispatchEvent(new CompositionEvent('compositionstart'));
          input(field,'HD01');routeKey(field,'Enter');
          if(popup.hidden)return false;
          el(field).dispatchEvent(new CompositionEvent('compositionend'));
          routeKey(field,'Enter',{repeat:true});
          if(popup.hidden)return false;
          routeKey(field,'Enter');if(project!==1)return false;
          sjDesktop.importText('资料');
          for(const flags of [{repeat:true},{ctrlKey:true},{metaKey:true},{isComposing:true}])
            routeKey('#drop .fpin','2',{altKey:true,code:'Digit2',...flags});
          return !drop.hidden && !items.length;
        """))
