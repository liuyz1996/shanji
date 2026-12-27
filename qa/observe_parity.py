"""Print observations using simulated documents and an isolated Qt workspace.

Run python -B -m qa.observe_parity from the application source directory.
A successful process only means the seven scenarios completed. Compare the
printed observations with docs/switch-review before deciding feature parity.
"""

import json
import unittest

from PySide6.QtTest import QTest

from qa.surface import SurfaceHarness
from qa.test_collection import FileCollection
from shanji import __version__


def note(case, payload):
    print(case, json.dumps(payload, ensure_ascii=False), flush=True)


class Findings(SurfaceHarness):
    def test_search(self):
        note(
            "search",
            self.js("""
          items=['12V 资料','12V 待办','12V 收藏','无关记录'].map((t,i)=>({id:i+1,p:0,k:'text',t,src:i?'邮件':'微信',time:'12:30',todo:i===1,star:i===2}));
          serial=6;
          history=[{t:'12V 旧版本',src:'变更',p:0,origin:'邮件',time:'11:00'},{t:'记忆专属词',src:'修改',p:0,origin:'微信',time:'12:16'}];
          const rows=()=>[...list.querySelectorAll('article')].map(n=>Number(n.dataset.id)||'history-'+n.dataset.h);
          const result={};
          for (const i of [0,1,2,3]) {
            go(i);click('#find'); input('#search input',i===3?'记忆专属词':'12V');
            result['tab'+i]=rows();
          }
          go(0);origin='微信';render();click('nav [data-tab="3"]');
          result.origin=origin;result.visible=rows();result.all=history.length;
          result.hidden=el('#sjSource').closest('label').hidden;
          return result;
        """),
        )

    def test_title(self):
        note(
            "convert",
            self.js("""
          add(asText('电源需要改成 12V'),0,true);
          const row=items[0];changeUse([row],1,0);
          detail(row);input('#titleTask','改成 5V 后重新报价');click('#saveT');
          const task=row.t;changeUse([row],0,0);
          const result={task,display:row.t,storedTask:row.savedTitle,original:row.originalText};
          changeUse([row],1,0);result.nextTask=row.t;return result;
        """),
        )

    def test_record(self):
        note(
            "editLog",
            self.js("""
          add(asText('原话 12V'),0,true);const before=history.length;
          const row=items[0];detail(row);const canChange=!!el('#popup .intentrow,#popup [data-cmd=correct]');
          input('#edit','修改 5V');click('#update');const edit=history.length;
          detail(row);const text=row.t, original=row.originalText;click('#remove');
          return {before,edit,removed:history.length,canChange,text,original,remaining:items.length,undo:!!el('#toast button')};
        """),
        )

    def test_feedback(self):
        self.js("putMany([asText('消息 A')],0,0)")
        self.assertTrue(self.flush())
        QTest.qWait(160)
        self.js("putMany([asText('消息 A'),asText('消息 B')],0,0)")
        self.assertTrue(self.flush())
        QTest.qWait(180)
        note(
            "receipt",
            self.js("""
          const toast=el('#toast');const raw=toast.innerText;
          click('#toast .doit');const options=popup.innerText;
          click('#dismiss');
          return {count:items.length,raw,options,afterCancel:!toast.hidden,undoVisible:!!toast.querySelector('button')&&!toast.hidden};
        """),
        )

    def test_completion(self):
        note(
            "completion",
            self.js("""
          add(asText('完成测试'),1,true);go(1);
          const a=history.length;
          click('#list .check');
          return {done:items[0].done,historyDelta:history.length-a,undo:!!el('#toast button')&&!el('#toast').hidden};
        """),
        )

    def test_lookup(self):
        note(
            "fuzzyProjects",
            self.js("""
          projects=['宏达科技 / 门禁','宏达科技 / 商务','宏达电子 / 电源'];
          pinnedIds=[0,1,2];usedIds=[0,1,2];syncKeys();selectP(0);
          sjDesktop.importText('测试客户');
          const e=el('#drop .fsearch input');
          input('#drop .fsearch input','宏达 / 商务');
          const result={before:e.value,choices:[...drop.querySelectorAll('button[data-to]')].map(n=>n.innerText)};
          e.dispatchEvent(new KeyboardEvent('keydown',{key:'Tab',bubbles:true,cancelable:true}));
          result.after=e.value;sjDesktop.dismissPicker();return result;
        """),
        )


class FolderFindings(FileCollection):
    def test_batch(self):
        (self.scope / "宏达商务").mkdir()
        self.capture()
        note(
            "folders",
            self.js("""
          input('#folderSearch','宏达商务');
          const exact=document.querySelectorAll('.folder-choice').length;
          input('#folderSearch','宏达商物');
          const fuzzy=document.querySelectorAll('.folder-choice').length;
          input('#folderSearch','测试目录新建');
          el('#folderSearch').dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',ctrlKey:true,bubbles:true,cancelable:true}));
          return {exact,fuzzy,create:!!el('#confirmChild'),selection:el('#drop .sj-purpose [aria-pressed=true]').innerText};
        """),
        )
        self.confirm("#confirmChild")
        row = self.store.data["items"][0]
        note(
            "createCtrl",
            {
                "todo": bool(row.get("todo")),
                "originalExists": self.original.is_file(),
                "bytesIntact": self.original.read_bytes() == b"%PDF-synthetic",
                "empty": not any((self.scope / "测试目录新建").iterdir())
                if (self.scope / "测试目录新建").is_dir()
                else None,
            },
        )
        self.capture(root=False)
        self.js("""
          input('#folderSearch','宏达商务');
          el('#folderSearch').dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',ctrlKey:true,bubbles:true,cancelable:true}));
        """)
        self.wait_for("drop.hidden && !quickActive")
        self.assertTrue(self.flush())
        note("existingCtrl", {"todo": bool(self.store.data["items"][0].get("todo"))})
        self.capture(root=False)
        self.js("""
          click('#drop .sj-purpose [data-purpose="1"]');
          input('#folderSearch','先选待办的测试目录');
        """)
        self.press("Enter")
        self.confirm("#confirmChild")
        row = self.store.data["items"][0]
        note(
            "explicitTodo",
            {
                "todo": bool(row.get("todo")),
                "originalIntact": self.original.read_bytes() == b"%PDF-synthetic",
                "empty": not any((self.scope / "先选待办的测试目录").iterdir()),
            },
        )


def main():
    print("Shanji", __version__, flush=True)
    suite = unittest.TestSuite(
        [
            unittest.defaultTestLoader.loadTestsFromTestCase(Findings),
            FolderFindings("test_batch"),
        ]
    )
    return not unittest.TextTestRunner(verbosity=1).run(suite).wasSuccessful()


if __name__ == "__main__":
    raise SystemExit(main())
