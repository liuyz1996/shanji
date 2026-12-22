"""Offline Qt/Chromium checks for the self-contained appearance gallery."""
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import monotonic

from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, Qt, QUrl
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWebEngineCore import QWebEnginePage
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication

import pack

HERE = Path(__file__).resolve().parent
THEMES = ("mist", "linen", "night")
LOOK = {
    "todo": "#list .group .sj-task-thumb", "materials": "#list .photo", "star": "#list .starred",
    "history": "#list [data-h]", "search": "#search:not([hidden])", "empty": "#blank",
    "capture": "#drop .sj-thumbnail img", "text": "#captureSource", "fuzzy": "#drop .frow",
    "zoom": "#drop .sj-zoom", "file": ".folder-choice", "batch": "#drop details[open] .sj-entry",
    "receipt":"#toast .sj-receipt-photo", "projects":"#projectChooser", "new":"#projectName",
    "edit":"#titleTask", "card":".sj-detail-picture img", "purpose":".intentrow",
    "move":"#projectChooser", "removed":"#toast button", "menu":"#panelMenu:not([hidden])",
    "more":".actionlist", "inbox":".sj-queue", "logs":"#logManager .logEntry",
    "help":"#popup p", "exit":"#quitConfirm:not([hidden])"
}
CORE_JS = """
const el = s => document.querySelector(s), click = s=>el(s).click();
const input = (s,t)=>{const f=el(s); f.value=t;f.dispatchEvent(new Event('input',{bubbles:true}));};
const key = (s,k,opts={})=>el(s).dispatchEvent(new KeyboardEvent('keydown',
    {key:k,bubbles:true,cancelable:true,...opts}));
const seen = node => node && !!node.getClientRects().length;
"""


class Console(QWebEnginePage):
    def __init__(self, view):
        super().__init__(view)
        self.errors = []

    def javaScriptConsoleMessage(self, level, message, line, source):
        if level == self.JavaScriptConsoleMessageLevel.ErrorMessageLevel:
            self.errors.append((message[:135], line))


class TestWindow:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.view = QWebEngineView()
        self.view.setWindowFlag(Qt.WindowTransparentForInput, True)
        self.view.setAttribute(Qt.WA_ShowWithoutActivating)
        self.view.setWindowOpacity(0)
        self.page = Console(self.view)
        self.view.setPage(self.page)
        self.view.resize(1276, 780)
        self.view.show()

    def js(self, code, frame=None):
        results = []
        script = "JSON.stringify((()=>{" + CORE_JS + """
          try{return {data:(()=>{""" + code + """})()};}
          catch(e){return {fault:String(e).slice(0,160),line:String(e.stack).slice(0,130)};}
        })())"""
        (frame or self.page).runJavaScript(script,0,results.append)
        for _ in range(600):
            if results:
                break
            QTest.qWait(12)
        assert results and results[0], ("no reply",code[:80],self.page.errors[:2])
        result = json.loads(results[0])
        assert "fault" not in result, result
        return result.get("data")

    def eventually(self, code, timeout=12):
        start = monotonic()
        while monotonic()-start < timeout:
            if self.js(code):
                return
            QTest.qWait(40)
        raise AssertionError((code[:120],self.page.errors[:3],
            self.js("return Array.from(document.querySelectorAll('.variant')).map(a=>[a.dataset.skin,a.dataset.error])")))

    def load(self, file):
        spy = QSignalSpy(self.view.loadFinished)
        self.view.load(QUrl.fromLocalFile(str(file)))
        assert spy.wait(25000) and spy.at(0)[0]
        self.ready()

    def ready(self):
        self.eventually("""return !!el('.variant:not([hidden]) iframe') &&
           !el('.variant:not([hidden]) .pending') && !el('.variant:not([hidden])[data-error]')""")
        QTest.qWait(110)

    def frames(self):
        return {self.js("return window.previewConfig.skin", f):f for f in self.page.mainFrame().children()}

    def select(self, scene):
        self.js("click('#sceneMenu [data-scene=\""+scene+"\"]')")
        self.ready()

    def all_states(self):
        checks = 0
        assert self.js("return document.querySelectorAll('#sceneMenu button').length")==len(LOOK)
        for scene,selector in LOOK.items():
            if scene!="todo":
                self.select(scene)
            frames=self.frames()
            assert sorted(frames)==sorted(THEMES),frames.keys()
            for name, f in frames.items():
                details=self.js("""
                  const target=el("""+json.dumps(selector)+"""),menu=el('#panelMenu'),list=el('#list'),
                    r=el('#shelf').getBoundingClientRect(),d=el('#drop .fbody');
                  return {
                    key:previewConfig.scene,visible:!!seen(target),ready:target?.tagName!=='IMG'||target.naturalWidth>0,
                    origin:originSecure(),box:[r.x,r.y,r.width,r.height,innerWidth,innerHeight].map(Math.round),
                    clipped:el('#shelf').scrollWidth>el('#shelf').clientWidth+2,
                    extra:menu.scrollHeight-menu.clientHeight,list:list.scrollHeight-list.clientHeight,
                    rows:d?.querySelectorAll('.frow')?.length,overflow:d?d.scrollHeight-d.clientHeight:0
                  };
                  function originSecure(){return window.origin==='null'}
                """,f)
                assert details["key"]==scene and details["visible"] and details["ready"],(name,scene,details)
                assert details["origin"] and not details["clipped"],(name,scene,details)
                x,y,w,h,vw,vh=details["box"]
                assert (x,y,w,h)==(0,0,vw,vh) and (w,h) in {(356,572),(372,436)}, (name,scene,details)
                if scene=="todo":
                    assert details["list"]<=1,(name,scene,details)
                if scene=="menu":
                    assert details["extra"]<=1,(name,scene,details)
                if scene=="capture":
                    assert details["rows"]==6 and details["overflow"]<=1,(name,scene,details)
                checks+=1
            print(scene,"OK",flush=True)
        print(checks,"styled states passed",flush=True)

    def smoke_interactions(self):
        self.select("capture")
        frames=self.frames()
        for name,f in frames.items():
            result=self.js("""
              const s='#drop .fsearch input';
              const before=items.length;
              input(s,'宏达商物');click('#drop .sj-thumbnail');
              const opened=!!el('.sj-zoom');key('.sj-zoom','Escape');
              const held=el(s).value;
              key(s,'Tab');const accepted=el(s).value;
              key(s,'Enter');
              return [opened,held,accepted,items.length-before,items[0].p,items[0].src,quickActive];
            """,f)
            assert result==[True,'宏达商物','宏达商务',1,3,'截图',False], (name,result)
        QTest.qWait(300)
        for name,f in frames.items():
            assert self.js("""
              const b=el('#toast button:not(.doit)');
              if(!seen(b))return false;
              const count=items.length;
              b.click();
              return items.length===count-1;
            """,f), name
        self.select("todo")
        a,b=self.frames()['mist'],self.frames()['linen']
        assert self.js("click('article[data-id=\"11\"] .check');return items.find(v=>v.id===11).done",a)
        assert not self.js("return items.find(v=>v.id===11).done",b)
        self.select("removed")
        for f in self.frames().values():
            assert self.js("click('#toast button');return items.some(v=>v.id===11)",f)
        self.select("projects")
        for f in self.frames().values():
            assert self.js("""
              const s='#projectChooser input';
              input(s,'yh');key(s,'Enter');return project===49 && popup.hidden;
            """,f)
        print("Zoom, spelling, Tab, Enter, undo, project 50 and independent state passed",flush=True)

    def screenshots(self, output):
        directory = Path(output).resolve()
        directory.mkdir(parents=True,exist_ok=True)
        self.view.resize(1276,780)
        self.js("click('[data-mode=all]')")
        self.ready()
        for key in ('todo','materials','capture','menu'):
            if key!='todo':
                self.select(key)
            self.eventually("return [...document.querySelectorAll('.mat iframe')].every(i=>getComputedStyle(i).opacity==='1')")
            QTest.qWait(1250)
            above,height=self.js("""
                const arr=Array.from(document.querySelectorAll('.variant:not([hidden])')).map(
                   n=>n.getBoundingClientRect());
                const view=el('#stage').getBoundingClientRect();
                const top=Math.max(view.top,Math.min(...arr.map(r=>r.top))-20);
                const bottom=Math.min(view.bottom,Math.max(...arr.map(r=>r.bottom))+34);
                return [Math.ceil(top),Math.floor(bottom-top)]
            """)
            out=directory/(key+'.png')
            assert self.view.grab(QRect(0,above,self.view.width(),height)).save(str(out))
            print(out,flush=True)
            if key=='todo':assert self.view.grab().save(str(directory/'gallery.png'))

    def annotation(self):
        # From the task preset switch one window manually to a scrolled materials
        # view. Round-trip a real rectangle and untrusted plain text through a
        # standalone browser download. Nothing leaves the temporary directory.
        self.select("todo")
        first=self.frames()["mist"]
        self.js("""
          click('nav button[data-tab="0"]');list.scrollTop=54;
          input('#quick input','UIONLY_PRIVATE_TEST_805');
        """,first)
        QTest.qWait(200)
        scroll=self.js("return Math.round(list.scrollTop)",first)
        assert scroll>0,scroll
        x,y=self.js("""
          click('#pen');
          const r=el('[data-skin="mist"] .screen-layer').getBoundingClientRect();
          return [Math.round(r.left+45),Math.round(r.top+167)];
        """)
        target=self.view.focusProxy()
        for kind, point in [(QEvent.MouseButtonPress,QPoint(x,y)),
                            (QEvent.MouseMove,QPoint(x+138,y+65)),
                            (QEvent.MouseButtonRelease,QPoint(x+138,y+65))]:
            b=Qt.NoButton if kind==QEvent.MouseMove else Qt.LeftButton
            buttons=Qt.NoButton if kind==QEvent.MouseButtonRelease else Qt.LeftButton
            QApplication.sendEvent(target,QMouseEvent(kind,QPointF(point),QPointF(target.mapToGlobal(point)),
                                                      b,buttons,Qt.NoModifier))
            QTest.qWait(60)
        label=self.js("return [el('#noteDialog').open,el('#noteTarget').textContent]")
        assert label == [True,"清透白 · 资料"],label
        note='测试 <b>边距</b> 与 & $& </script> 的文本'
        self.js("input('#comment',"+json.dumps(note)+");el('#noteForm').requestSubmit()")
        QTest.qWait(180)
        assert self.js("return el('#counter').textContent==='1' && !!el('.box')")
        files=[]
        def save(request):
            files.append(request)
            request.setDownloadDirectory(str(self.folder))
            request.setDownloadFileName("review.html")
            request.accept()

        self.page.profile().downloadRequested.connect(save)
        self.js("click('#review');click('#exportHtml')")
        for _ in range(400):
            if files and files[0].isFinished():
                break
            QTest.qWait(35)
        self.page.profile().downloadRequested.disconnect(save)
        target_file=self.folder/"review.html"
        assert target_file.exists()
        source=target_file.read_text(encoding="utf-8")
        assert "UIONLY_PRIVATE_TEST_805" not in source
        assert note not in source and 'class="variant" data-skin' not in source
        self.load(target_file)
        self.eventually("return !el('#drawer').hidden && !!el('.jump span')")
        assert self.js("return el('.jump span').textContent")==note
        self.js("click('.jump')")
        self.ready()
        self.eventually("return !!el('[data-skin=mist] .box')")
        first=self.frames()['mist']
        assert self.js("return [tab,Math.round(list.scrollTop),q.value]",first)==[0,scroll,'']
        print("Annotation rectangle, scrolled view, safe export and reopen passed",flush=True)

    def layout(self):
        self.select("todo")
        self.js("click('[data-mode=pair]')")
        self.ready()
        assert self.js("return !!el('.variant[data-skin=base]:not([hidden]) iframe')")
        for w,h in ((1440,900),(1280,720),(1024,768),(768,820),(390,844),(360,680)):
            self.view.resize(w,h);QTest.qWait(110)
            assert self.js("""return document.documentElement.scrollWidth<=innerWidth+1 &&
               [...document.querySelectorAll('.variant:not([hidden]) .mat')].every(n=>{
               const r=n.getBoundingClientRect();return r.left>=0 && r.right<=innerWidth+1 &&
                 r.top>=0 && r.bottom<=innerHeight+1})"""),(w,h)
        self.view.resize(1276,780)
        QTest.qWait(120)
        self.js("click('[data-mode=all]')")
        self.ready()
        print("Comparison layout and six viewports passed",flush=True)


if __name__ == '__main__':
    assert pack.generate()==(HERE/'index.html').read_bytes(), 'Rebuild the HTML first'
    with TemporaryDirectory(prefix='Visual-QA-') as tmp:
        os.environ.update(LOCALAPPDATA=tmp,APPDATA=tmp)
        app = QApplication(sys.argv[:1])
        test=TestWindow(tmp)
        try:
            test.load(HERE/'index.html')
            if sys.argv[1:2] == ['--shots']:
                test.screenshots(sys.argv[2] if len(sys.argv)>2 else HERE/'screens')
            else:
                test.all_states()
                test.smoke_interactions()
                test.layout()
                test.annotation()
            assert not test.page.errors,test.page.errors[:5]
        finally:
            test.view.hide()
            test.view.deleteLater()
            QTest.qWait(120)
