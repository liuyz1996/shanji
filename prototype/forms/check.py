"""Offline UI tests against the shippable HTML, independent of Windows user data."""
import json
import os
import sys
import tempfile
from pathlib import Path
from time import monotonic
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt, QUrl
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication

from pack import HERE, build


INTRO = """
const el=s=>document.querySelector(s),all=s=>Array.from(document.querySelectorAll(s)),
  click=s=>el(s).click(),act=(key,root='')=>click(root+' [data-act="'+key+'"]'),
  fill=(s,q)=>{const n=el(s);n.value=q;n.dispatchEvent(new Event('input',{bubbles:true}));},
  key=(s,k,opts={})=>el(s).dispatchEvent(new KeyboardEvent('keydown',{key:k,code:k,bubbles:true,cancelable:true,...opts})),
  scene=s=>click('[data-scene-btn="'+s+'"]'), visible=n=>n&&!!n.getClientRects().length,
  field='#capturePick input', pick='#capturePick .pick-field',
  esc=()=>key('body','Escape'), nav=k=>click('.category [data-id="'+k+'"]'),
  box=s=>el(s).getBoundingClientRect(), title=()=>el('.project-name b')?.textContent,
  shown=s=>!!visible(el(s));
"""
SCENES={'folder':'.folder-mode .tile-columns','desk':'#draft','text':'.original-bubble',
        'shot':'.capture-shot .polaroid','file':'#folderQuery','strip':'.strip-mode .film'}


class Inspector(QWebEnginePage):
    def __init__(self,profile,view):
        super().__init__(profile,view)
        self.errors=[]

    def javaScriptConsoleMessage(self, level, message, line, source):
        if level==self.JavaScriptConsoleMessageLevel.ErrorMessageLevel:
            self.errors.append((line,message[:190]))


class Tests:
    def __init__(self, folder):
        self.temp=Path(folder)
        self.view=QWebEngineView()
        self.profile=QWebEngineProfile(self.view)
        self.page=Inspector(self.profile,self.view)
        self.view.setPage(self.page)
        self.view.setAttribute(Qt.WA_ShowWithoutActivating)
        self.view.setWindowFlag(Qt.WindowTransparentForInput,True)
        self.view.setWindowOpacity(0)
        self.view.resize(1440,900)
        self.view.show()

    def js(self,code):
        replies=[]
        source="JSON.stringify((()=>{"+INTRO+"""
        try{return {v:(()=>{"""+code+"""})()}}
        catch(e){return {problem:String(e).slice(0,125),where:e.stack.slice(0,195)}}
        })())"""
        self.page.runJavaScript(source,0,replies.append)
        for _ in range(550):
            if replies:
                break
            QTest.qWait(12)
        assert replies and replies[0], (code[:100],self.page.errors[:3])
        result=json.loads(replies[0])
        assert 'problem' not in result,(result, code[:230])
        assert not self.page.errors,self.page.errors[:5]
        return result.get("v")

    def until(self,test):
        start=monotonic()
        while monotonic()-start<12:
            if self.js("return !!("+test+")"):return
            QTest.qWait(38)
        raise RuntimeError(test)

    def load(self, path=HERE/'index.html'):
        observer=QSignalSpy(self.view.loadFinished)
        self.view.load(QUrl.fromLocalFile(str(path.resolve())))
        assert observer.wait(30000) and observer.at(0)[0]
        self.until("shown('.folder-mode') && el('.is-board img').naturalWidth && el('.is-diagram img').naturalWidth")
        QTest.qWait(350)

    def go(self, name):
        self.js("scene("+json.dumps(name)+")")
        self.until("shown("+json.dumps(SCENES[name])+")")
        QTest.qWait(220)

    def keyboard(self):
        self.go("desk")
        result=self.js("""
          const d=el('#draft');fill('#draft','青禾方案第一稿');d.focus();d.setSelectionRange(2,4);
          act('take','.message-stack');
          const total=el(field).placeholder,focused=el(field)===document.activeElement;
          const top=Math.round(box(field).top),count=all('.pick-row').length;
          if(!shown('#draft') || box('#drop').left<box('#draft').right)throw Error('Work area was covered');
          fill(field,'宏达商物');
          const isFuzzy=shown('.pick-results.fuzzy');
          const stable=Math.abs(box(field).top-top)<2;
          key(field,'Tab');
          const accepted=el(field).value;
          key(field,'Enter');
          return [total.includes('50'),count,focused,stable,isFuzzy,accepted,
             el('#stage').dataset.scene,el('#toast').textContent.includes('宏达科技 › 商务'),
             document.activeElement===d,d.value,d.selectionStart,d.selectionEnd];
        """)
        assert result==[True,6,True,True,True,'宏达科技 / 商务','desk',True,True,'青禾方案第一稿',2,4],result
        result=self.js("""
          act('view-saved','#toast');const saved=title();
          const present=el('#library').textContent.includes('请按新方案');
          scene('strip');return [saved,present,el('#library').textContent.includes('请按新方案')];
        """)
        assert result==['商务',True,True],result
        self.js("scene('folder');click('.file-tab[data-id=\"6\"]')")
        print("Context, selection, six targets, Tab and both layouts OK",flush=True)

    def transitions(self):
        self.go('shot')
        shape=self.js("""
          const start=box(field).top;
          fill(field,'hdsw');
          act('zoom','#previewPane');
          const large=shown('#loupe img');esc();
          const v=el(field).value;
          const focus=el(field)===document.activeElement;
          const found=all('.pick-row').map(e=>e.textContent);
          fill(field,'宏达门禁');key(field,'Enter',{ctrlKey:true});
          const done=el('#toast').innerText;
          act('view-saved','#toast');return [large,focus,v,found,done,shown('.task-line img')];
        """)
        assert shape[:3]==[True,True,'hdsw'] and any("宏达" in s for s in shape[3]) and '待办' in shape[4] and shape[5],shape
        self.js("nav('data');scene('file')")
        summary=self.js("""
          const caption=el('#previewPane').textContent;
          fill('#folderQuery','宏达法务');key('#folderQuery','Enter');
          const before=shown('#dir-name'); const label=el('#dir-name').value;
          esc();const returned=shown('#folderQuery');
          fill('#folderQuery','宏达商务');key('#folderQuery','Enter');
          return [caption.includes('仅关联原件'),before,label,returned,el('#toast').textContent];
        """)
        assert summary[:4]==[True,True,'法务',True] and '商务' in summary[4],summary
        self.js("act('undo','#toast')")
        self.go('text')
        assert self.js("""
          fill(field,'宏达商物');key(field,'Enter');
          const title=el('#toast').innerText;
          return title.includes('商物') && !title.includes('商务');
        """)
        self.go('text')
        assert self.js("""
          click('.pick-all'); const fifty=all('.pick-row').length;
          click('.pick-all');click('.recent-group .pick-pin');
          const prompt=shown('.swap-project');click('.swap-project[data-replace=back]');
          esc();return fifty===51 && prompt && !shown('#drop');
        """)
        print("Thumbnail, zoom, Ctrl+Enter, spellings, pin safety, linking and undo OK",flush=True)

    def editing(self):
        self.js("scene('folder');nav('todo');click('[data-record=\"7\"]')")
        result=self.js("""
          fill('#edit-title','校对 12V 新报价');fill('#due','周一');
          act('edit-project','#sheet');click('#projectPicker [data-id="1"] .pick-name');
          let t=el('#edit-title').value;let d=el('#due').value;
          scene('shot');esc();
          let preserved=el('#edit-title').value===t;
          el('#editor').requestSubmit();
          click('.file-tab[data-id="1"]');return [t,d,preserved,el('#library').textContent.includes('校对 12V')];
        """)
        assert result==['校对 12V 新报价','周一',True,True],result
        self.js("nav('data');click('.file-tab[data-id=\"6\"]')")
        result=self.js("""
          fill('#quick','待完成的快速记录');el('#quick').focus();el('#quick').setSelectionRange(2,5);
          scene('text');click('#capturePick [data-id="7"] [data-mode="todo"]');
          const f=el('#quick');
          return [f===document.activeElement,f.selectionStart,f.selectionEnd,title(),f.value];
        """)
        assert result==[True,2,5,'门禁','待完成的快速记录'],result
        result=self.js("""
          fill('#quick','<b>仅演示</b>');el('#compose').requestSubmit();
          const card=el('#library article');
          const plain=!card.querySelector('p b')&&card.innerText.includes('<b>');
          card.click();act('remove','#sheet');
          const removed=!el('#library').textContent.includes('仅演示');
          act('undo','#toast');
          return [plain,removed,el('#library').textContent.includes('仅演示')];
        """)
        assert result==[True,True,True],result
        self.js("act('menu','.tools');act('logs','#sheet');esc();act('reset');act('reset-yes','#sheet')")
        print("Editor returns, route change, quick draft, literal content and delete/undo OK",flush=True)

    def gestures(self):
        self.go('desk')
        result=self.js("""
          const before=el('#stage').dataset.scene;
          const tap=()=>['keydown','keyup'].forEach(t=>el('#draft').dispatchEvent(
            new KeyboardEvent(t,{key:'Alt',code:'AltLeft',altKey:t==='keydown',bubbles:true,cancelable:true})));
          act('pretendShot');
          const silent=!shown('#drop');
          tap();const once=!shown('#drop');
          tap();const twice=shown('.capture-shot');
          esc();return [before,silent,once,twice,el('#stage').dataset.scene];
        """)
        assert result==['desk',True,True,True,'desk'],result
        value=self.js("""
          const f=el('#draft');fill('#draft','青禾灯具的亮度调整为 90%');f.focus();f.setSelectionRange(0,4);
          f.dispatchEvent(new KeyboardEvent('keydown',{key:'Alt',code:'AltLeft',altKey:true,bubbles:true,cancelable:true}));
          f.dispatchEvent(new PointerEvent('pointerdown',{button:0,altKey:true,bubbles:true,cancelable:true}));
          const txt=el('.original-bubble p')?.textContent;esc();
          return [txt,f===document.activeElement,f.selectionStart,f.selectionEnd];
        """)
        assert value==['青禾灯具',True,0,4],value
        QTest.qWait(390)
        self.go('text')
        self.js("""
          const f=el(field);f.dispatchEvent(new CompositionEvent('compositionstart'));
          f.value="h'd's'w";f.dispatchEvent(new InputEvent('input',{isComposing:true,inputType:'insertCompositionText'}));
        """)
        QTest.qWait(80)
        outcome=self.js("""
          const f=el(field),b=el('.pick-row[data-id="7"] [data-mode="star"]');
          key(field,'Enter',{isComposing:true});
          b.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true,button:0}));
          f.value='很多事物';f.dispatchEvent(new CompositionEvent('compositionend'));
          f.dispatchEvent(new InputEvent('input',{inputType:'insertText'}));
          b.dispatchEvent(new PointerEvent('pointerup',{bubbles:true,button:0}));
          const kept=b.isConnected;b.click();
          return [kept,el('#toast').textContent.includes('宏达科技 › 商务'),el('#toast').textContent.includes('收藏')];
        """)
        assert outcome==[True,True,True],outcome
        self.js("act('reset');act('reset-yes','#sheet')")
        print('Local double key, point selection, interrupted IME and focus passed',flush=True)

    def drag(self,a,b):
        target=self.view.focusProxy()
        for typ,coord in ((QEvent.MouseButtonPress,a),(QEvent.MouseMove,b),(QEvent.MouseButtonRelease,b)):
            pos=QPoint(*map(round,coord))
            button=Qt.NoButton if typ==QEvent.MouseMove else Qt.LeftButton
            buttons=Qt.NoButton if typ==QEvent.MouseButtonRelease else Qt.LeftButton
            QApplication.sendEvent(target,QMouseEvent(typ,QPointF(pos),QPointF(target.mapToGlobal(pos)),button,buttons,Qt.NoModifier))
            QTest.qWait(75)

    def docking(self):
        self.view.resize(1360,850)
        self.go('folder')
        start=self.js("const r=box('.window-bar');return [r.left+r.width*.4,r.top+r.height/2]")
        self.drag(start,[start[0]-275,start[1]])
        self.until("shown('#edge') && el('#edge').dataset.side==='left'")
        QTest.qWait(220)
        self.js("click('.edge-tags .etag')")
        self.until("shown('.folder-mode')")
        QTest.qWait(260)
        self.js("act('pin-window','.tools')")
        start=self.js("const r=box('.window-bar');return [r.left+r.width*.4,r.top+r.height/2]")
        self.drag(start,[start[0]-300,start[1]])
        assert self.js("return shown('.folder-mode')&&!shown('#edge')"),"Pin failed"
        self.js("act('menu','.tools');act('reset-pos','#sheet')")
        QTest.qWait(260)
        dims=self.js("const r=box('.size-grip');return [r.x+8,r.y+8,box('#manager').width,box('#manager').left]")
        self.drag(dims[:2],[dims[0]+63,dims[1]+25])
        end=self.js("const r=box('#manager');return [r.width,r.left]")
        assert end[0]>dims[2]+45 and abs(end[1]-dims[3])<2,(dims,end)
        QTest.qWait(220)
        self.js("act('reset');act('reset-yes','#sheet')")
        print('Dock, pin, drag and resize OK',flush=True)

    def notes(self):
        self.go('desk')
        self.js("fill('#draft','PRIVATE_UNSAVED_DATA_439');scene('shot');fill(field,'宏达商物')")
        QTest.qWait(350)
        x,y=self.js("""act('relabel');
          const a=box('.pick-results');click('#annotate');return [a.x+40,a.y+19]""")
        self.drag((x,y),(x+165,y+70))
        self.until("shown('.fr-dialog textarea')")
        note='样例 <b>留白</b> $& </script> 测试'
        self.js("fill('.fr-dialog textarea',"+json.dumps(note)+");el('.fr-dialog form').requestSubmit()")
        self.until("el('#noteCount').textContent==='1'")
        files=[]
        def save(request):
            files.append(request)
            request.setDownloadDirectory(str(self.temp))
            request.setDownloadFileName("sample.html")
            request.accept()
        self.profile.downloadRequested.connect(save)
        self.js("click('#notes');click('.fr-html')")
        for _ in range(300):
            if files and files[0].isFinished():
                break
            QTest.qWait(30)
        self.profile.downloadRequested.disconnect(save)
        saved=self.temp/'sample.html'
        assert saved.exists()
        contents=saved.read_text(encoding='utf-8')
        assert note not in contents and 'PRIVATE_UNSAVED_DATA_439' not in contents
        self.load(saved)
        self.until("shown('.fr-jump')")
        assert self.js("return el('.fr-jump span').textContent")==note
        self.js("click('.fr-jump')")
        self.until("shown('.fr-num') && shown('.capture-shot .fuzzy')")
        assert self.js("return el(field).value==='宏达商物' && el('.preview-badge').textContent.includes('图片')")
        print('Annotation export, sanitization and restored image state passed',flush=True)

    def sizes(self):
        for width,height in ((1440,900),(1280,720),(1024,768),(820,670),(600,835),(390,844),(360,720)):
            self.view.resize(width,height)
            QTest.qWait(120)
            for s in SCENES:
                self.go(s)
                shape=self.js("""
                  let clips=[];
                  for(const node of all('#manager,#drop,.pick-field,.pick-foot,.category,#scenes,#compose,.all-projects,.pick-results')){
                    if(!seenX(node))continue;
                    const r=node.getBoundingClientRect();
                    if(r.left< -1||r.right>innerWidth+1||r.top< -1||r.bottom>innerHeight+1)
                      clips.push([node.id||node.className,Math.round(r.left),Math.round(r.top),Math.round(r.right),Math.round(r.bottom)]);
                  }
                  function seenX(n){return n.getClientRects().length}
                  return [clips,el('#stage').clientWidth,document.documentElement.scrollWidth,innerWidth];
                """)
                assert shape[0]==[] and shape[1]<=shape[3]+2 and shape[2]<=shape[3]+2,(width,height,s,shape)
            print("Layout",width,height,"OK",flush=True)
        self.view.resize(1280,800)
        QTest.qWait(160)

    def screenshots(self,directory):
        directory.mkdir(parents=True,exist_ok=True)
        QTest.qWait(1550)
        self.js("const style=document.createElement('style');style.textContent='*{animation:none!important;transition:none!important}';document.head.append(style)")
        for key in ['folder','shot','text','file','strip','desk','live','todo']:
            self.view.resize(1300,810)
            QTest.qWait(160)
            if key=='todo':
                self.go('folder');self.js("nav('todo')")
            elif key=='live':
                self.go('desk')
                self.js("el('#draft').focus();act('take','.message-stack')")
            else:self.go(key)
            self.js("return document.body.offsetHeight")
            QTest.qWait(1450)
            assert self.view.grab().save(str(directory/(key+'.png')))
            print(key,'rendered',flush=True)


def main():
    assert build()==(HERE/'index.html').read_bytes()
    with tempfile.TemporaryDirectory(prefix="Shanji-Forms-") as tmp:
        os.environ.update(LOCALAPPDATA=tmp,APPDATA=tmp)
        application=QApplication([])
        test=Tests(tmp)
        try:
            test.load()
            if sys.argv[1:2]==['--screens']:
                test.screenshots(Path(sys.argv[2]) if len(sys.argv)>2 else HERE/'screens')
            else:
                test.keyboard()
                test.transitions()
                test.editing()
                test.gestures()
                test.sizes()
                test.docking()
                test.notes()
                assert not test.page.errors,test.page.errors
        finally:
            test.view.hide()
            test.view.deleteLater()
            QTest.qWait(140)
        application.quit()


if __name__=='__main__':
    main()
