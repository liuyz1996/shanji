"""F1 acceptance checks. Synthetic browser files and a private temporary store."""
from PySide6.QtTest import QTest

from qa.surface import SurfaceHarness


class BatchReview(SurfaceHarness):
    def setUp(self):
        super().setUp()
        self.before = set(self.store.files.glob("*/*"))
        self.js("""
          window.addFiles = (...files) => {
            const dt = new DataTransfer();
            for (const [name, content] of files) dt.items.add(new File([content], name));
            el('#drop .lead').dispatchEvent(new DragEvent('drop',
              {dataTransfer:dt, bubbles:true, cancelable:true}));
          };
          window.removeAt = i => drop.querySelectorAll('.sj-remove')[i].click();
          sjDesktop.importText('先换成蓝底');
          addFiles(['报价单.txt','A'.repeat(2048)], ['报价单.txt','B']);
        """)

    def assert_copies(self, expected):
        self.assertTrue(self.flush())
        new_files = set(self.store.files.glob("*/*")) - self.before
        self.assertCountEqual([path.read_bytes() for path in new_files], expected)
        for rows in (self.store.data["items"], [h["value"] for h in self.store.data["history"]]):
            self.assertCountEqual([self.store.resolve(row["attachment"]) for row in rows], new_files)
            self.assertTrue(all(row["captureNote"] == "先换成蓝底" for row in rows))

    def test_same_name_remove_second_append_and_submit(self):
        state = self.js("""
          const review = el('#drop details.sj-review');
          const collapsed = !review.open;
          input('#drop .fsearch input','客户');
          click('#drop summary');
          const label = review.querySelectorAll('.sj-remove')[1].getAttribute('aria-label');
          const sizes = [...review.querySelectorAll('.sj-size')].map(node => node.dataset.size);
          removeAt(1);
          const removed = [el('#drop details').open, !!el('#drop .sj-undo'),
                           el('#drop .fsearch input').value, selected.t];
          addFiles(['封面.txt','C']);
          const appended = [!!el('#drop .sj-undo'), el('#drop .fsearch input').value];
          click('#drop .sj-purpose [data-purpose="1"]');
          click('#drop [data-to="49"][data-mode="0"]');
          return [collapsed,label,sizes,removed,appended];
        """)
        self.assertTrue(state[0])
        self.assertIn("2", state[1])
        self.assertIn("报价单.txt", state[1])
        self.assertEqual(state[2], ["2 KB", "1 KB"])
        self.assertEqual(state[3:], [[True, True, "客户", "报价单.txt"], [False, "客户"]])
        self.assert_copies([b"A" * 2048, b"C"])
        self.assertTrue(all(row["todo"] and row["p"] == 49 for row in self.store.data["items"]))

    def test_only_latest_removal_undoes_and_cancel_writes_nothing(self):
        state = self.js("""
          addFiles(['校样.txt','C']);
          click('#drop summary');
          const [a,b,c] = queued;
          removeAt(0);
          const first = selected === b;
          removeAt(0);
          const last = selected === c && queued.length === 1;
          el('#drop .sj-remove')?.click();
          const safe = selected === c && queued.length === 1;
          click('#drop .sj-undo');
          const restored = selected === b && queued.length === 2 && queued[0] === b && queued[1] === c;
          const canUndoAgain = !!el('#drop .sj-undo:not(:disabled):not([hidden])');
          click('#drop .cancel');
          return [first,last,safe,restored,canUndoAgain,quickActive,selected,queued];
        """)
        self.assertEqual(state, [True, True, True, True, False, False, None, None])
        self.assert_copies([])

    def test_review_in_project_form_preserves_name_and_purpose(self):
        state = self.js("""
          click('#drop [data-cmd="new"]');
          input('#projectName','交付确认');
          el('#projectPurpose').value='2';
          el('#projectPurpose').dispatchEvent(new Event('change',{bubbles:true}));
          click('#popup summary'); click('#popup .sj-remove');
          return [el('#projectName').value,el('#projectPurpose').value,projects.length,items.length];
        """)
        self.assertEqual(state, ["交付确认", "2", 50, 0])
        self.assert_copies([])
        self.js("click('#okProject')")
        self.assert_copies([b"B"])
        item, = self.store.data["items"]
        self.assertTrue(item["star"])
        self.assertEqual(self.store.data["projects"][item["p"]], "交付确认")

    def test_quick_panel_review_is_reachable(self):
        self.js("addFiles(['长文件名'.repeat(20)+'.txt','C']);click('#drop summary')")
        QTest.qWait(150)
        result = self.js("""
          const hit = node => {
            const b=node.getBoundingClientRect(), panel=shelf.getBoundingClientRect();
            const target=document.elementFromPoint(b.left+b.width/2,b.top+b.height/2);
            return node.contains(target) && b.left>=panel.left && b.right<=panel.right &&
                   b.top>=panel.top && b.bottom<=panel.bottom;
          };
          const remove = [...drop.querySelectorAll('.sj-remove')];
          const visible = remove.length===3 && remove.every(hit);
          removeAt(1);
          return [shelf.offsetWidth,shelf.offsetHeight,visible,hit(el('#drop .sj-undo')),
                  hit(el('#drop .fsearch input')),hit(el('#drop .sj-purpose [data-purpose="1"]')),
                  hit(el('#drop [data-to="0"][data-mode="0"]'))];
        """)
        # 300 px base, 177 px expanded review, 56 px capture note.
        self.assertEqual(result, [526, 533, True, True, True, True, True])
        self.js("click('#drop .cancel')")

    def test_minimum_panel_scroll_remove_then_undo(self):
        self.js("""
          click('#drop .cancel');
          shelf.style.setProperty('--panel-w','336px');
          shelf.style.setProperty('--panel-h','320px');
          zones(null);
          addFiles(['A.txt','A'],['B.txt','B'],['C.txt','C']);
          click('#drop summary');
        """)
        QTest.qWait(150)
        result = self.js("""
          const hit = node => {
            const b = node.getBoundingClientRect();
            return node.contains(document.elementFromPoint(b.left+b.width/2, b.top+b.height/2));
          };
          const last = drop.querySelectorAll('.sj-remove')[2];
          last.scrollIntoView({block:'nearest'});
          const before = [shelf.offsetWidth,shelf.offsetHeight,hit(last)];
          last.click();
          const undo = el('#drop .sj-undo');
          const after = [hit(undo),hit(el('#drop .fsearch input')),hit(el('#drop [data-cmd="new"]'))];
          undo.click();
          return [...before,...after,queued.map(v=>v.t)];
        """)
        self.assertEqual(result, [336, 320, True, True, True, True, ["A.txt", "B.txt", "C.txt"]])
        self.js("click('#drop .cancel')")
