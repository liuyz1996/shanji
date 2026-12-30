"""Qt/WebEngine acceptance checks on a fresh isolated workspace. No global hook."""
import json
import tempfile
import unittest
from unittest.mock import patch

from PySide6.QtCore import QEvent, QEventLoop, QObject, QTimer
from PySide6.QtTest import QTest, QSignalSpy
from PySide6.QtWidgets import QApplication

from shanji.desktop.window import Desktop
from shanji.storage.workspace import Workspace

app = QApplication.instance() or QApplication([])
app.setQuitOnLastWindowClosed(False)


class Watch(QObject):
    def __init__(self):
        super().__init__()
        self.changes = []

    def eventFilter(self, obj, event):
        if event.type() in (QEvent.Move, QEvent.Resize):
            self.changes.append(obj.geometry().getRect())
        return False


class SurfaceHarness(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.store = Workspace(folder.name)
        cls.addClassCleanup(cls.store.close)
        cls.window = Desktop(smoke=True, store=cls.store)
        cls.addClassCleanup(cls.window.hide)
        cls.addClassCleanup(cls.window.storage.writer.drain)
        spy = QSignalSpy(cls.window.loaded)
        if not spy.wait(15000):
            raise RuntimeError("WebEngine not ready")
        QTest.qWait(300)

    def js(self, code):
        result = []
        script = """(() => {
          const el=s=>document.querySelector(s), click=s=>el(s).click();
          const input=(s,t)=>{let i=el(s);i.value=t;i.dispatchEvent(new Event('input'))};
          try { return JSON.stringify({value:(()=>{""" + code + """})()}); }
          catch(e){return JSON.stringify({error:String(e),stack:e.stack})}
        })()"""
        self.window.page.runJavaScript(script, 0, result.append)
        for _ in range(500):
            QTest.qWait(10)
            if result:
                break
        self.assertTrue(result and result[0], "JS callback missing")
        obj = json.loads(result[0])
        self.assertNotIn("error", obj)
        return obj.get("value")

    def setUp(self):
        self.js("""
          if(quickActive)close();stop();popup.hidden=true;menu.hidden=true;
          shelf.style.removeProperty('--panel-x');shelf.style.removeProperty('--panel-y');
          shelf.style.removeProperty('--panel-w');shelf.style.removeProperty('--panel-h');
          for (const k of Object.keys(window.sjFolderRefs || {})) delete window.sjFolderRefs[k];
          projects=Array.from({length:50},(_,i)=>'项目'+String(i+1).padStart(2,'0'));
          projects[49]='客户交付';
          items=[];history=[];serial=1;pinnedIds=[0,1,2];usedIds=[0,3,1,4,5,6];
          syncKeys();selectP(0);go(0);el('#toast').hidden=true;
        """)
        QTest.qWait(180)

    def flush(self):
        self.js("window.qaSaved=null; flushWorkspace().then(ok=>window.qaSaved=ok)")
        for _ in range(150):
            result = self.js("return window.qaSaved")
            if result is not None:
                return result
            # Let Python workers run while the page is waiting for a real ACK.
            # QTest polling can starve file identity checks on Windows.
            loop = QEventLoop()
            QTimer.singleShot(20, loop.quit)
            loop.exec()
        self.fail("Workspace save did not complete")

    def tearDown(self):
        # A DOM assertion can finish before FileReader has delivered its final
        # chunk. Never reset the next case or close SQLite during that write.
        self.assertTrue(self.flush())
        self.assertFalse(self.store.pending)

    def wait_items(self, count):
        for _ in range(200):
            QTest.qWait(20)
            if self.store.data and len(self.store.data["items"]) == count:
                return
        self.fail(f"Expected {count} persisted items")


class Surface(SurfaceHarness):
    def test_missing_image_keeps_metadata(self):
        result = self.js("""
          add({k:'img',t:'模拟图片.png',sub:'模拟说明',attachment:'a'.repeat(32)});
          const item=items[0], row=list.querySelector('article');
          const cardText=row.textContent, broken=!!row.querySelector('img');
          detail(item);
          return [cardText.includes('模拟说明'),cardText.includes('本地图片副本缺失'),
                  broken,popup.textContent.includes('本地图片副本缺失')];
        """)
        self.assertEqual(result, [True, True, False, True])
        self.wait_items(1)
        item, = self.store.data["items"]
        self.assertEqual((item["k"], item["sub"], item["attachment"]),
                         ("img", "模拟说明", "a"*32))

    def test_chooser(self):
        result = self.js("""
          click('#pickP');
          const ids=()=>[...document.querySelectorAll('#projectChooser .frow')].map(r=>+r.dataset.pid);
          const first=ids();
          click('#projectChooser [data-pin="3"]');
          const before=[...pinnedIds];
          click('#projectChooser [data-cmd="back"]');
          const cancel=[...pinnedIds];
          click('#projectChooser [data-pin="3"]');click('#projectChooser [data-swap="1"]');
          const after=ids();
          click('#projectChooser [data-cmd="all"]');
          let pages=[ids()];
          for(let i=0;i<8;i++){click('#projectChooser [data-cmd="next"]');pages.push(ids())}
          const last=el('#projectChooser [data-cmd="next"]').disabled;
          input('#projectChooser input','khjf');const found=ids();
          return [first,before,cancel,after,pages,last,found];
        """)
        self.assertEqual(result, [[0,1,2,3,4,5], [0,1,2], [0,1,2], [0,3,2,1,4,5],
                                  [list(range(i, min(i+6,50))) for i in range(0,50,6)], True, [49]])

    def test_three_projects_and_purposes(self):
        rows = self.js("""
          for(let p=0;p<3;p++)for(let m=0;m<3;m++){
            sjDesktop.importText('QA-'+p+'-'+m);
            const purposes=drop.querySelectorAll('.sj-purpose [data-purpose]');
            const target=el('#drop [data-to="'+p+'"][data-mode="0"]');
            if(purposes.length!==3 || drop.querySelectorAll('[data-to="'+p+'"]').length!==1)
              throw Error('Expected a shared purpose selector and one destination per project');
            if(shelf.offsetWidth!==526 || shelf.offsetHeight!==300)throw Error('Unexpected quick picker dimensions');
            for(const node of [...purposes,target]){
              const b=node.getBoundingClientRect();
              if(!node.contains(document.elementFromPoint(b.x+b.width/2,b.y+b.height/2)))
                throw Error('Unavailable project or purpose control');
            }
            click('#drop .sj-purpose [data-purpose="'+m+'"]');
            if(!quickActive || purposes[m].getAttribute('aria-pressed')!=='true')
              throw Error('Selecting a purpose must not submit');
            target.click();
            if(quickActive || !document.body.classList.contains('open'))throw Error('lost panel');
            if(project!==0 || tab!==0)throw Error('Import changed the active project or tab');
          }
          return items.map(v=>[v.t,v.p,!!v.todo,!!v.star]).reverse();
        """)
        expected = [[f"QA-{p}-{m}",p,m==1,m==2] for p in range(3) for m in range(3)]
        self.assertEqual(rows, expected)
        self.wait_items(9)
        saved = self.store.data["items"]
        self.assertEqual([[v["t"], v["p"], bool(v.get("todo")), bool(v.get("star"))]
                          for v in reversed(saved)], expected)

    def test_manual_and_literal_text(self):
        result = self.js("""
          sjDesktop.importText('');
          click('#drop [data-to="0"][data-mode="0"]');
          const guard=quickActive && items.length===0;
          const t='<b id="qa-literal">客户 & 单据📎</b>';
          input('#drop .lead input',t);
          click('#drop [data-to="2"][data-mode="0"]');
          return [guard,items.length,items[0].p,items[0].t===t,!!el('#qa-literal'),quickActive];
        """)
        self.assertEqual(result, [True,1,2,True,False,False])

    def test_task_edit_delete_undo(self):
        result = self.js("""
          sjDesktop.importText('初稿');click('#drop .sj-purpose [data-purpose="1"]');
          click('#drop [data-to="1"][data-mode="0"]');
          detail(items[0]);input('#titleTask','定稿');el('#ew').value='稍后';
          click('#epPick');click('#taskFind [data-to="2"]');click('#saveT');
          const edited=[items[0].t,items[0].p,items[0].later];
          detail(items[0]);click('#delT');const count=items.length;
          click('#toast button');return [edited,count,items.length,items[0].t];
        """)
        self.assertEqual(result, [["定稿",2,True],0,1,"定稿"])
        self.wait_items(1)
        self.assertEqual(self.store.data["items"][0]["t"], "定稿")

    def test_minimum_menu(self):
        self.js("""
          shelf.style.setProperty('--panel-w','336px');shelf.style.setProperty('--panel-h','320px');
          click('#pin');el('#mod').value='Control';el('#mod').dispatchEvent(new Event('change'));
        """)
        QTest.qWait(300)
        metrics = self.js("""
          const r=shelf.getBoundingClientRect(), h=el('#help');h.scrollIntoView({block:'nearest'});
          const b=h.getBoundingClientRect(), x=b.x+b.width/2,y=b.y+b.height/2;
          return [r.width,r.height,r.bottom,b.bottom,h.contains(document.elementFromPoint(x,y))];
        """)
        self.assertEqual(metrics[:2],[336,320])
        self.assertTrue(metrics[-1] and metrics[3] <= metrics[2], metrics)

    def test_drop_batch(self):
        self.js("""
          const dt=new DataTransfer();
          dt.items.add(new File(['one'],'清单.txt',{type:'text/plain'}));
          dt.items.add(new File(['two'],'清单.txt',{type:'text/plain'}));
          zones(null);
          click('#drop .sj-purpose [data-purpose="1"]');
          el('#drop [data-to="2"][data-mode="0"]').dispatchEvent(
            new DragEvent('drop',{dataTransfer:dt,bubbles:true,cancelable:true}));
        """)
        self.wait_items(2)
        rows = self.store.data["items"]
        self.assertTrue(all(v["todo"] and v["p"] == 2 for v in rows))
        copies = [self.store.resolve(v["attachment"]).read_bytes() for v in rows]
        self.assertCountEqual(copies, [b"one", b"two"])

    def test_save_retry(self):
        self.wait_items(0)
        before = self.store.data
        with patch.object(self.store, "save", side_effect=OSError("simulated")), \
                self.assertLogs("shanji.desktop.storage_bridge", "ERROR") as log:
            self.js("add(asText('复测保存'))")
            for _ in range(100):
                QTest.qWait(30)
                if self.js("return !el('#toast').hidden && el('#toast button')?.textContent==='重试'"):
                    break
            else:
                self.fail("Missing retry button")
            self.assertEqual(before, self.store.data)
        self.assertIn("workspace.save_failed", log.output[0])
        self.js("click('#toast button')")
        self.wait_items(1)
        self.assertEqual(self.store.data["items"][0]["t"], "复测保存")

    def test_note_operation_log(self):
        with self.assertLogs("shanji", "INFO") as log:
            self.js("""
              click('#pin');
              [...menu.querySelectorAll('button')].find(b=>b.textContent==='随手写').click();
              input('#localNote','private-marker-796');
            """)
            QTest.qWait(350)
        self.assertEqual(self.store.data["paper"], "private-marker-796")
        messages = "\n".join(log.output)
        self.assertNotIn("private-marker-796", messages)
        self.assertIn("workspace.commit", messages)
        self.assertIn("打开随手写", messages)
        with self.assertLogs("shanji", "INFO") as collected:
            self.js("click('#collectNote')")
            self.wait_items(1)
        self.assertEqual(self.store.data["items"][0]["t"], "private-marker-796")
        self.assertIn("收进闪记", "\n".join(collected.output))
        self.assertNotIn("private-marker-796", "\n".join(collected.output))

    def test_click_geometry(self):
        self.js("add(asText('资料'));el('#toast').hidden=true")
        QTest.qWait(300)
        watch = Watch()
        for widget in (self.window, self.window.view):
            widget.installEventFilter(watch)
            self.addCleanup(widget.removeEventFilter,watch)
        for i in range(40):
            tab = (i+1)%4
            self.assertEqual(self.js(f"click('nav [data-tab=\"{tab}\"]');return tab"), tab)
            QTest.qWait(35)
        for _ in range(5):
            self.assertTrue(self.js("click('#pickP');return !popup.hidden"))
            QTest.qWait(60)
            self.assertTrue(self.js("click('#dismiss');return popup.hidden"))
            QTest.qWait(60)
        QTest.qWait(250)
        self.assertEqual(watch.changes, [])
