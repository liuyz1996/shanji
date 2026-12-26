"""Check the desktop import sheet using only SurfaceHarness fixtures."""
from qa.surface import SurfaceHarness


class CompactPicker(SurfaceHarness):
    def setUp(self):
        super().setUp()
        self.js("""
          projects.splice(0,6,'宏达科技 / 门禁','青禾电器 / 智能照明','恒大电子 / 门锁主板',
                          '宏达科技 / 商务','北辰 / 电源模块','恒大电子 / 商务');
          window.pickKey=(key,extra={})=>el('#drop .fsearch input').dispatchEvent(
            new KeyboardEvent('keydown',{key,bubbles:true,cancelable:true,...extra}));
          sjDesktop.importText('确认电压 12V');
        """)

    def test_one_mode_bar_and_six_project_targets_at_all_sizes(self):
        for reading in ('standard', 'large', 'comfort'):
            with self.subTest(reading=reading):
                measurements = self.js("""
                  document.documentElement.dataset.reading='%s';
                  const visible=node=>{
                    const r=node.getBoundingClientRect(), panel=shelf.getBoundingClientRect();
                    return r.left>=panel.left && r.right<=panel.right &&
                      r.top>=panel.top && r.bottom<=panel.bottom &&
                      node.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));
                  };
                  const modes=[...drop.querySelectorAll('.sj-purpose button')];
                  const rows=[...drop.querySelectorAll('.fbody .frow')];
                  const ok=modes.every(b=>visible(b)&&b.offsetWidth>130&&b.offsetHeight>=44&&
                    b.scrollWidth<=b.clientWidth+1&&b.querySelector('svg').clientWidth>=18);
                  const good=rows.every(n=>{
                    const b=n.querySelector('[data-to]'),text=b?.querySelector('span');
                    return n.querySelectorAll('[data-to]').length===1&&visible(b)&&
                      text.scrollWidth<=text.clientWidth+1;
                  });
                  return [modes.length,rows.length,ok,good];
                """ % reading)
                self.assertEqual(measurements, [3, 6, True, True])

    def test_empty_enter_and_matching_initials_need_explicit_destination(self):
        state = self.js("""
          pickKey('Enter');
          if(!quickActive)return [false];
          input('#drop .fsearch input','hdsw');
          const ids=[...drop.querySelectorAll('.frow')].map(r=>r.dataset.pid).sort();
          pickKey('Enter');
          return [quickActive,items.length,ids,!!el('#drop .frow.focus')];
        """)
        self.assertEqual(state, [True, 0, ['3','5'], False])
        self.js("""
          pickKey('ArrowDown');pickKey('ArrowDown');
          click('#drop [data-purpose="1"]');pickKey('Enter');
        """)
        self.wait_items(1)
        row, = self.store.data['items']
        self.assertEqual((row['p'], row['todo']), (5, True))

    def test_switching_purpose_keeps_typed_query_and_caret(self):
        state = self.js("""
          const field=el('#drop .fsearch input');
          input('#drop .fsearch input','宏达商务');
          field.setSelectionRange(1,3);
          const star=el('#drop [data-purpose="2"]');
          star.querySelector('svg').dispatchEvent(new MouseEvent('click',{bubbles:true}));
          const report=[document.activeElement===field,field.selectionStart,field.selectionEnd,
                        field.value,star.getAttribute('aria-pressed'),items.length];
          pickKey('Enter');
          return report;
        """)
        self.assertEqual(state, [True,1,3,'宏达商务','true',0])
        self.wait_items(1)
        row, = self.store.data['items']
        self.assertEqual((row['p'], row['star']), (3,True))

    def test_cancel_does_not_carry_purpose_into_next_import(self):
        self.js("""
          click('#drop [data-purpose="2"]');
          click('#drop .cancel');sjDesktop.importText('另一份');
          click('#drop [data-to="0"]');
        """)
        self.wait_items(1)
        row, = self.store.data['items']
        self.assertFalse(row.get('star') or row.get('todo'))

    def test_append_and_new_project_back_keep_purpose(self):
        selection = self.js("""
          click('#drop [data-purpose="2"]');
          input('#drop .fsearch input','宏达门禁');
          sjDesktop.importText('第二项');
          click('#drop [data-cmd="new"]');
          const mode=el('#projectPurpose').value;
          click('#backPick');
          return [mode,el('.sj-purpose [aria-pressed=true]').dataset.purpose,queued.length];
        """)
        self.assertEqual(selection,['2','2',2])
        self.js("click('#drop [data-to=\"0\"]')")
        self.wait_items(2)
        self.assertTrue(all(item['star'] for item in self.store.data['items']))

    def test_one_matching_child_of_two_same_prefix_clients_is_not_auto_selected(self):
        state = self.js("""
          projects[4]='宏达电器 / 物料';
          input('#drop .fsearch input','宏达商务');
          const choice=el('#drop [data-to="3"]');
          const snapshot=[choice.innerText,choice.title,!!el('#drop .frow.focus')];
          pickKey('Enter');
          return [...snapshot,quickActive,items.length];
        """)
        self.assertEqual(state, ['宏达科技 › 商务','宏达科技 / 商务',False,True,0])
        self.js("input('#drop .fsearch input','宏达科技商务');pickKey('Enter')")
        self.wait_items(1)
        self.assertEqual(self.store.data['items'][0]['p'],3)

    def test_switching_to_folders_and_back_keeps_the_selected_purpose_and_search(self):
        state = self.js("""
          input('#drop .fsearch input','宏达商务');
          click('#drop [data-purpose="2"]');
          click('#switchFolders');
          const before=[el('#folderSearch').value,
            el('#drop .sj-purpose [aria-pressed=true]').dataset.purpose];
          click('#switchFolders');
          const after=[el('#drop .fsearch input').value,
            el('#drop .sj-purpose [aria-pressed=true]').dataset.purpose];
          pickKey('Enter');
          return [before,after];
        """)
        self.assertEqual(state, [['宏达商务','2'],['宏达商务','2']])
        self.wait_items(1)
        row, = self.store.data['items']
        self.assertEqual((row['p'],row['star']),(3,True))
