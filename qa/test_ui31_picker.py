"""03.1 quick capture and batch confirmation in a private Qt workspace."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtTest import QTest

from qa.surface import SurfaceHarness
from shanji.storage.references import LocalFile
from shanji.storage.workspace import Workspace


class Picker031(SurfaceHarness):
    def setUp(self):
        super().setUp()
        self.area = Path(self.enterContext(TemporaryDirectory()))
        self.js("""
          projects.splice(0,6,'宏达科技 / 门禁','青禾电器 / 智能照明','恒大电子 / 门锁主板',
                          '宏达科技 / 商务','北辰 / 电源模块','恒大电子 / 商务');
          syncKeys();
          window.checkPoint = n => {
            const r=n.getBoundingClientRect(), box=shelf.getBoundingClientRect();
            return r.width>0 && r.height>0 && r.left>=box.left && r.right<=box.right+1 &&
              r.top>=box.top && r.bottom<=box.bottom+1 &&
              n.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));
          };
        """)

    def tearDown(self):
        self.js("""
          if (quickActive) sjDesktop.dismissPicker();
          document.documentElement.dataset.reading='comfort';
          delete window.checkPoint;
        """)
        self.window.collection.pool.waitForDone(3000)
        super().tearDown()

    def wait_for(self, condition):
        for _ in range(160):
            if self.js("return " + condition):
                return
            QTest.qWait(20)
        self.fail(condition)

    def files(self):
        sources = []
        for name in ("接线说明.txt", "报价清单.xlsx", "电路图纸.pdf"):
            path = self.area / name
            path.write_bytes(name.encode())
            sources.append(self.store.references.offer(LocalFile.inspect(path)))
        self.js("sjDesktop.importFiles({shortcut:true,files:" + json.dumps(sources) + "})")
        self.wait_for("!!el('#drop .sj-review') && !!el('#folderSearch')")
        self.js("click('#drop summary')")

    def test_three_reading_levels_and_six_direct_targets(self):
        self.js("sjDesktop.importText('电源电压改成 12V')")
        self.wait_for("el('#drop .lead>.sj-mark')?.naturalWidth > 0")
        for level in ("standard", "comfort", "large"):
            with self.subTest(level=level):
                size = [585, 356] if level == "large" else [526, 336]
                self.js(f"document.documentElement.dataset.reading='{level}'")
                layout = self.js("""
                  const track=el('#drop .sj-purpose'), mark=el('#drop .lead>.sj-mark');
                  const buttons=[...track.querySelectorAll('button')];
                  const rows=[...drop.querySelectorAll('.sj-pick-row [data-to]')];
                  const pin=el('#drop .fpin i.dot');
                  return [[shelf.offsetWidth,shelf.offsetHeight],mark.offsetWidth,
                    [track.offsetHeight,getComputedStyle(track).paddingTop],
                    buttons.filter(checkPoint).length,rows.filter(checkPoint).length,
                    [pin.offsetWidth,pin.offsetHeight],checkPoint(el('#switchFolders'))];
                """)
                self.assertEqual(layout, [size, 31, [54, "4px"], 3, 6, [17, 13], True])

    def test_escape_during_transition_reopens_as_material(self):
        state = self.js("""
          sjDesktop.importText('未提交的材料');
          click('#drop [data-purpose="2"]');
          const field=el('#drop .fsearch input');
          const escape=composing=>field.dispatchEvent(new KeyboardEvent('keydown',
            {key:'Escape',bubbles:true,cancelable:true,isComposing:composing}));
          escape(true);
          const composing=quickActive&&sjPicker.mode()===2;
          escape(false);
          const cancelled=!quickActive && drop.hidden;
          sjDesktop.importText('新材料');
          const active=drop.querySelectorAll('.sj-purpose button[aria-pressed=true]');
          const style=getComputedStyle(active[0]);
          return [composing,cancelled,active.length,sjPicker.mode(),items.length,
            style.backgroundImage.includes('linear-gradient'),style.color];
        """)
        self.assertEqual(state, [True, True, 1, 0, 0, True, "rgb(255, 255, 255)"])

    def test_rapid_purpose_changes_preserve_composition_and_commit_once(self):
        result = self.js("""
          sjDesktop.importText('输入电压改成 12V');input('#drop .fsearch input','宏达商务');
          const key=(key,extra={})=>document.activeElement.dispatchEvent(
            new KeyboardEvent('keydown',{key,bubbles:true,cancelable:true,...extra}));
          const field=el('#drop .fsearch input');
          const mode=i=>el('#drop [data-purpose="'+i+'"]');
          field.setSelectionRange(1,3);
          mode(2).click();mode(0).click();mode(1).focus();key('ArrowRight');
          const selected=[...drop.querySelectorAll('.sj-purpose button[aria-pressed=true]')];
          const keyboard=document.activeElement===mode(2);
          mode(2).click();key('Enter',{isComposing:true});
          const before=[selected.length,keyboard,sjPicker.mode(),field.value,field.selectionStart,
            field.selectionEnd,document.activeElement===field,items.length];
          key('ArrowDown');key('Enter');
          return before;
        """)
        self.assertEqual(result, [1, True, 2, "宏达商务", 1, 3, True, 0])
        self.assertTrue(self.flush())
        (item,) = self.store.data["items"]
        self.assertEqual((item["p"], item["star"], bool(item.get("todo"))), (3, True, False))

    def test_copy_counts_follow_mixed_batch_and_reopen(self):
        self.files()
        result = self.js("""
          const label=()=>el('#drop .folder-copy').textContent;
          const initial=[label(),el('#keepSmall').checked,
            [...drop.querySelectorAll('.sj-remove')].every(checkPoint)];
          click('#keepSmall');click('#switchFolders');
          const chosen=label();
          click('#drop .sj-entry:nth-child(2) .sj-remove');
          const reduced=label();click('#drop .sj-undo');
          const back=label();click('#drop .sj-remove');
          const onlyLinks=[label(),!!el('#keepSmall')];click('#drop .sj-undo');
          const restored=label();
          click('#drop [data-to="3"]');
          return [initial,chosen,reduced,back,onlyLinks,restored];
        """)
        self.assertEqual(result, [
            ["仅关联 · 可另存 1/3", False, True], "另存副本 1/3", "另存副本 1/2",
            "另存副本 1/3", ["仅关联原件", False], "另存副本 1/3",
        ])
        self.assertTrue(self.flush())
        self.wait_for("el('#toast').innerText.includes('已另存副本 1/3')")
        view = Workspace(self.store.folder)
        try:
            self.assertEqual(len(view.data["items"]), 3)
            for row in view.data["items"]:
                source = self.area / row["t"]
                self.assertEqual(row["p"], 3)
                self.assertEqual(view.references.source(row["sourceRef"]), source)
                self.assertEqual(source.read_bytes(), source.name.encode())
                if source.suffix == ".txt":
                    self.assertEqual(view.resolve(row["attachment"]).read_bytes(), source.read_bytes())
                else:
                    self.assertNotIn("attachment", row)
        finally:
            view.close()

    def test_constrained_batch_all_controls_can_be_scrolled_into_view(self):
        self.files()
        self.js("click('#switchFolders')")
        for level in ("standard", "comfort", "large"):
            with self.subTest(level=level):
                self.js(f"document.documentElement.dataset.reading='{level}'")
                result = self.js("""
                  const style=document.documentElement.style;
                  const saved=style.cssText;
                  try {
                    style.setProperty('--work-max-height','276px');
                    style.setProperty('--work-max-width','336px');
                    const [width,height]=[shelf.offsetWidth,shelf.offsetHeight];
                    const first=checkPoint(el('#drop [data-to]'));
                    const rows=drop.querySelectorAll('.sj-remove,.sj-purpose button,.fsearch input,.ffoot button,[data-to]');
                    const failures=[];
                    for (const n of rows) {
                      n.scrollIntoView({block:'nearest'});
                      if (!checkPoint(n)) failures.push(n.textContent||n.className);
                    }
                    return [width,height,first,rows.length,failures];
                  } finally {
                    // Each reading level must start on the first project, not
                    // at the end of the scroll exercise from the prior level.
                    el('#drop .fbody').scrollTop=0;
                    el('#drop .sj-review ul').scrollTop=0;
                    drop.scrollTop=0;
                    style.cssText=saved;
                  }
                """)
                self.assertEqual(result, [336, 276, True, 17, []])

    def test_new_project_does_not_resize_again_after_hidden_review_disposal(self):
        self.files()
        state = self.js("""
          click('#switchFolders');
          const expanded = shelf.offsetHeight;
          click('#drop [data-cmd=new]');
          return [expanded,drop.hidden,!!el('#projectForm'),shelf.offsetHeight];
        """)
        self.assertEqual(state, [513, True, True, 410])
        self.wait_for("!el('#drop .sj-review')")
        self.assertEqual(self.js("return shelf.offsetHeight"), 410)
        self.js("click('#backPick')")
        self.assertEqual(self.js("return queued.length"), 3)

    def test_missing_original_stops_folder_commit_until_review(self):
        target = self.area / "测试收取目录"
        target.mkdir()
        self.store.references.add_root(target)
        self.files()
        self.js("click('#drop .folder-foot button:nth-child(2)')")
        self.wait_for("!!el('#drop .folder-choice')")
        source = self.area / "接线说明.txt"
        source.rename(self.area / "移走的说明.txt")
        self.js("click('#keepSmall');click('#drop .folder-choice')")
        self.wait_for("el('.folder-status').textContent.includes('重选原件')")
        self.assertTrue(self.js("""
          return quickActive && !items.length && queued.length===3 && el('#keepSmall').checked &&
            checkPoint(el('.folder-status button')) && checkPoint(el('#drop .sj-remove'));
        """))
        self.js("click('#drop .sj-remove');click('#drop .folder-choice')")
        self.wait_for("drop.hidden")
        self.assertTrue(self.flush())
        self.assertCountEqual([v["t"] for v in self.store.data["items"]], ["报价清单.xlsx", "电路图纸.pdf"])
        self.assertFalse(list(target.iterdir()))
