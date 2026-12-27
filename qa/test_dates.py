"""Calendar shortcuts on the real task form. Only the test page clock is replaced."""
from PySide6.QtTest import QTest

from qa.surface import SurfaceHarness


class TaskDates(SurfaceHarness):
    def test_local_date_boundaries_and_rollover_while_open(self):
        result = self.js("""
          const Clock=window.Date;
          let now=new Clock(2028,1,28,23,59);
          try {
            window.Date=class extends Clock {
              constructor(...args){super(...(args.length?args:[now.getTime()]))}
            };
            go(1);click('[data-new="0"]');
            const dates=()=>['today','tomorrow','monday'].map(key=>{
              const button=el('.sj-dates [data-date='+key+']');
              button.click();return el('#ed').value;
            });
            const monday=dates();
            now=new Clock(2028,1,29,0,1);
            const afterMidnight=dates();
            now=new Clock(2023,11,31,23,59);
            const sunday=dates();
            now=new Clock(2024,0,1,0,1);
            return [monday,afterMidnight,sunday,dates(),items.length];
          } finally {
            window.Date=Clock;
          }
        """)
        self.assertEqual(result, [
            ["2028-02-28", "2028-02-29", "2028-03-06"],
            ["2028-02-29", "2028-03-01", "2028-03-06"],
            ["2023-12-31", "2024-01-01", "2024-01-01"],
            ["2024-01-01", "2024-01-02", "2024-01-08"], 0,
        ])

    def test_sunday_keeps_one_active_shortcut_for_the_same_date(self):
        result = self.js("""
          const Clock=window.Date;
          const sunday=new Clock(2026,11,27,12,0);
          try {
            window.Date=class extends Clock {
              constructor(...args){super(...(args.length?args:[sunday.getTime()]))}
            };
            go(1);click('[data-new="0"]');
            const read=()=>[el('#ed').value,
              [...popup.querySelectorAll('.sj-dates [aria-pressed=true]')].map(n=>n.dataset.date)];
            input('#ed','2026-12-28');const typed=read();
            click('[data-date=monday]');const fromMonday=read();
            click('[data-date=tomorrow]');const fromTomorrow=read();
            click('[data-date=clear]');
            return [typed,fromMonday,fromTomorrow,read()];
          } finally {
            window.Date=Clock;
          }
        """)
        self.assertEqual(result, [
            ['2026-12-28', ['tomorrow']], ['2026-12-28', ['monday']],
            ['2026-12-28', ['tomorrow']], ['', []],
        ])

    def test_custom_text_clear_cancel_and_resave(self):
        result = self.js("""
          add({...asText('截止日期确认'),due:'展会结束前 17:00',star:true,priority:'重要'},1,true);
          const item=items[0];item.later=true;item.done=true;
          go(1);detail(item);
          const value=()=>el('#ed').value;
          const pressed=()=>[...popup.querySelectorAll('.sj-dates [aria-pressed=true]')]
                              .map(n=>n.dataset.date);
          const custom=[value(),pressed()];
          click('[data-date=monday]');const chosen=pressed();
          click('[data-date=clear]');const cleared=[value(),pressed(),el('[data-date=clear]').disabled];
          click('#dismiss');click('#draftGuard [data-act=draft-discard]');detail(item);
          const restored=value();
          click('[data-date=today]');input('#ed','本周 15:35');const manual=pressed();
          click('#saveT');
          return [custom,chosen,cleared,restored,manual,items.length];
        """)
        self.assertEqual(result, [
            ["展会结束前 17:00", []], ["monday"], ["", [], True],
            "展会结束前 17:00", [], 1,
        ])
        self.assertTrue(self.flush())
        item, = self.store.data["items"]
        self.assertEqual(item["due"], "本周 15:35")
        self.assertTrue(all(item[key] for key in ("todo", "done", "later", "star")))
        self.assertEqual(item["priority"], "重要")
        self.js("detail(items[0]);click('[data-date=clear]');click('#saveT')")
        self.assertTrue(self.flush())
        self.assertFalse(self.store.data["items"][0].get("due"))

    def test_new_task_project_picker_preserves_date(self):
        due, count = self.js("""
          go(1);click('[data-new="1"]');input('#titleTask','确认出样');
          click('[data-date=tomorrow]');
          const expected=el('#ed').value;
          click('#epPick');click('#taskFind [data-to="1"]');
          const count=el('#popup').querySelectorAll('.sj-dates').length;
          click('#saveT');return [expected,count];
        """)
        self.assertEqual(count, 1)
        self.assertRegex(due, r"^\d{4}-\d\d-\d\d$")
        self.assertTrue(self.flush())
        item, = self.store.data["items"]
        self.assertEqual((item["p"], item["due"], item["t"]), (1, due, "确认出样"))
        self.assertTrue(item["later"])

    def test_short_panel_can_reach_shortcuts_and_save(self):
        self.js("""
          shelf.style.setProperty('--panel-w','336px');shelf.style.setProperty('--panel-h','320px');
          go(1);click('[data-new="0"]');input('#titleTask','检查小窗');
        """)
        QTest.qWait(200)
        self.assertTrue(self.js("""
          const group=el('.sj-dates');group.scrollIntoView({block:'center'});
          return [...group.children].every(button=>{
            const r=button.getBoundingClientRect();
            return r.height>=29 && button.scrollWidth<=button.clientWidth &&
              button.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));
          });
        """))
        self.js("click('[data-date=today]')")
        QTest.qWait(160)
        self.assertTrue(self.js("""
          const btn=el('#saveT'),r=btn.getBoundingClientRect();
          return popup.clientWidth>=popup.scrollWidth &&
            btn.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));
        """))
