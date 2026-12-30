"""Compare real WebChannel surfaces with the offline prototype, using only fixtures.

Run python -B -m qa.desktop_parity PATH_TO_NEW_REPORT_DIR from the source root.
Both windows are non-interactive, transparent and isolated from the user's store.
The historical sample still provides the data and shared typography. The
approved 03.1 frame replaces the obsolete 299 px capture geometry.
"""
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from PySide6.QtCore import QPoint, QRect, Qt, QUrl
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
from PySide6.QtWebEngineWidgets import QWebEngineView

from qa.surface import SurfaceHarness
from shanji.services.clipboard import Clip
from shanji.storage.references import LocalFile

BASE = Path(__file__).resolve().parents[1]/'prototype'/'light-desk'/'index.html'
DESIGN = json.loads(Path(__file__).with_name("ui31_geometry.json").read_text(encoding="utf8"))
PURPOSE_TARGETS = dict(data=0,todo=1,star=2)
FIXTURES = """
  projects = ['宏达科技 / 门禁','青禾电器 / 智能照明','恒大电子 / 门锁主板',
    '宏达科技 / 商务','北辰 / 电源模块','云帆 / 蓝牙音箱','恒大电子 / 商务',
    ...Array.from({length:43}, (_,i) => '样例项目'+(i+8))];
  pinnedIds=[0,1,2]; usedIds=[0,3,1,4,5,6]; syncKeys();
  const today=new Date();
  const stamp=t=>[t.getFullYear(),t.getMonth()+1,t.getDate()].join('-');
  const rows=[
    ['控制板样机.png', 'img','10:46','文件',{img:assets[0],star:true,sub:'关联原件 · 2.48 MB'}],
    ['样机已收到，控制板的接口位置合适。','text','10:42','微信',{star:true,sub:'微信 · 林工'}],
    ['12V 电源输入保护与滤波','img','10:18','截图',{img:assets[1],sub:'截图 · 58 KB'}],
    ['门禁控制板 BOM V3.xlsx','file','09:56','文件',{sub:'XLSX · 186 KB'}],
    ['门禁产品规格书.pdf','file','09:32','文件',{sub:'PDF · 2.1 MB'}],
    ['请在周三前核对外壳尺寸，方便安排开模。','text','昨天','邮件',{sub:'邮件 · 林工'}],
    ['接口位置向左移动 2 mm。','text','昨天','手动',{}],
    ['确认第一轮试产排期','text','10:42','微信',{todo:true,star:true,priority:'重要',sub:'微信 · 林工'}],
    ['核对样机接口位置','text','10:26','文件',{todo:true,due:'明天',sub:'关联原件 · 2.48 MB'}],
    ['提交测试报告','text','09:25','邮件',{todo:true,later:true,due:'周五'}],
    ['确认端子型号','text','昨天','微信',{todo:true,done:true}],
    ['照明样板需要两套，周五前寄出，附测试报告。','text','10:49','邮件',{p:1,todo:true}],
    ['门锁主板尺寸不变，连接器换成卧式。','text','10:38','微信',{p:2}]
  ];
  items=rows.map(([t,k,time,src,extra],i)=>({t,k,time,src,p:0,id:i+1,
    created:stamp(new Date(today.getTime()-(time==='昨天'?86400000:0))), ...extra}));
  serial=30;history=[];origin='';selectP(0);go(0);el('#toast').hidden=true;
"""
COMMON = {
    'project': ('#islandToggle','#pickP'),
    'data': ('.category button[data-id=data]','nav [data-tab="0"]'),
    'tasks': ('.category button[data-id=todo]','nav [data-tab="1"]'),
    'first': ('#library article', '#list article'),
    'body': ('#library article .record-name b', '#list article .bodytext b, #list article .bodytext p'),
    'input': ('#quick','#quick input'),
}
MEASURE = """
  const panel=el(%s).getBoundingClientRect();
  const info={};
  for(const [key,s] of Object.entries(%s)){
    const n=el(s);if(!n)throw Error('Not found: '+key);
    const r=n.getBoundingClientRect();
    const top=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);
    info[key]={rect:[r.x-panel.x,r.y-panel.y,r.width,r.height].map(Math.round),
      font:parseFloat(getComputedStyle(n).fontSize),hit:n.contains(top)};
  }
  return {frame:[panel.x,panel.y,panel.width,panel.height].map(Math.round),controls:info};
"""


class PanelComparison(SurfaceHarness):
    directory = None

    def setUp(self):
        super().setUp()
        self.preview = QWebEngineView()
        self.addCleanup(self.preview.deleteLater)
        self.addCleanup(self.preview.close)
        self.profile = QWebEngineProfile(self.preview)
        self.preview.setPage(QWebEnginePage(self.profile, self.preview))
        self.preview.setWindowFlag(Qt.WindowTransparentForInput, True)
        self.preview.setAttribute(Qt.WA_ShowWithoutActivating)
        self.preview.setWindowOpacity(0)
        self.preview.resize(1440,900)
        spy = QSignalSpy(self.preview.loadFinished)
        self.preview.show()
        self.preview.load(QUrl.fromLocalFile(str(BASE)))
        self.assertTrue(spy.wait(16000) and spy.at(0)[0])
        QTest.qWait(530)
        self.measurements={}

    def html(self, script):
        with patch.object(self, "window", SimpleNamespace(page=self.preview.page())):
            return self.js(script)

    def snap(self, key, desktop=True, controls=None, selector=None):
        label="desktop" if desktop else "prototype"
        read=self.js if desktop else self.html
        panel=selector or ('#shelf' if desktop else '#manager')
        selectors={k:v[int(desktop)] for k,v in (controls or {}).items()}
        data=read(MEASURE % (json.dumps(panel),json.dumps(selectors)))
        x,y,w,h=data['frame']
        parent=self.window if desktop else self.preview
        pos=QPoint(x,y)
        if desktop:
            pos=self.window.view.mapTo(parent,pos)
        result=parent.grab(QRect(pos.x(),pos.y(),w,h))
        self.assertFalse(result.isNull())
        self.assertTrue(result.save(str(self.directory/f'{key}-{label}.png')))
        self.measurements.setdefault(key,{})[label]=data
        print(label,key,w,h,flush=True)

    def pair(self,key,controls,quick=False):
        QTest.qWait(430)
        self.snap(key,False,controls,'#drop' if quick else '#manager')
        self.snap(key,True,controls)

    def test_compare(self):
        self.js("projects=[];pinnedIds=[];usedIds=[];syncKeys();selectP(-1);go(0)")
        QTest.qWait(250)
        self.snap('blank')
        assets=self.html("""
          return ['.is-board img','.is-diagram img'].map(selector=>{
            const source=el(selector),copy=document.createElement('canvas');
            copy.width=source.naturalWidth;copy.height=source.naturalHeight;
            copy.getContext('2d').drawImage(source,0,0);
            return copy.toDataURL('image/png');
          })
        """)
        self.js('const assets='+json.dumps(assets)+';'+FIXTURES)
        QTest.qWait(300)
        self.assertTrue(self.js("return [...list.querySelectorAll('img.photo')].every(n=>n.naturalWidth>0)"))
        self.pair('floating',dict(COMMON,collect=('.orb-receive','#sjCollect')))
        self.js("""
          el('#list article:first-of-type').dispatchEvent(new PointerEvent('pointermove',
             {bubbles:true,pointerType:'mouse'}));
        """)
        QTest.qWait(570)
        self.assertTrue(self.window.peek.isVisible())
        self.assertTrue(self.window.peek.grab().save(str(self.directory/'detached-desktop.png')))
        self.window.peek.dismiss()
        self.js("click('nav [data-tab=\"1\"]')")
        self.html("click('.category button[data-id=todo]')")
        self.pair('tasks',COMMON)
        self.js("go(0);click('#sjSwitch')")
        self.html("click('.category button[data-id=data]');click('.island-core [data-act=manager-big]')")
        self.pair('library',dict(COMMON,project=('.project-name','#pickP'),
                                 folder=('.file-tab','.sj-folder')))
        self.js("click('#pin')")
        QTest.qWait(170)
        self.snap('settings')
        self.js("menu.hidden=true;click('#pickP')")
        QTest.qWait(240)
        self.snap('switch')
        self.js("popup.hidden=true;click('#hide')")
        QTest.qWait(300)
        self.window.import_text('电源从 24V 改为 12V，请按新方案重新报价。', QPoint(320,270))
        self.html("click('.source-row[data-source=message] .take-source')")
        self.pair('import', {
            'data':('[data-purpose=data]','#drop .sj-purpose [data-purpose="0"]'),
            'todo':('[data-purpose=todo]','#drop .sj-purpose [data-purpose="1"]'),
            'star':('[data-purpose=star]','#drop .sj-purpose [data-purpose="2"]'),
            'query':('#capturePick input','#drop .fsearch input')
        },True)
        self.js("sjDesktop.dismissPicker()")
        self.html("el('#capturePick .light-close')?.click();if(!el('#drop').hidden)click('#previewPane .light-close')")
        QTest.qWait(200)
        self.window.import_text(Clip('image',{'data':assets[1].split(',',1)[1], 'name':'电源输入保护.png','mime':'image/png'}))
        self.html("click('.source-row[data-source=shot] .take-source')")
        QTest.qWait(390)
        self.js('click(\'#drop .sj-purpose [data-purpose="1"]\')')
        self.html("click('#capturePick [data-purpose=todo]')")
        self.pair('image',{'task':('[data-purpose=todo]','#drop .sj-purpose [data-purpose="1"]')},True)
        self.js("sjDesktop.dismissPicker()")
        self.html("click('#previewPane .light-close')")
        QTest.qWait(260)
        base=Path(self.store.folder)
        original=base/'12V 电源原理图.pdf'
        original.write_bytes(b'%PDF-synthetic')
        root=base/'模拟项目'
        for name in ('宏达科技/门禁','宏达科技/商务','青禾电器/智能照明','恒大电子/门锁主板'):
            (root/name).mkdir(parents=True)
        self.window.import_text(LocalFile.inspect(original),QPoint(220,300))
        for _ in range(130):
            if self.js("return !!el('#drop .folder-intro')"):
                break
            QTest.qWait(35)
        QTest.qWait(230)
        self.snap('scope')
        self.store.references.add_root(root)
        self.js("click('.folder-foot button:nth-child(2)')")
        for _ in range(130):
            if self.js("return !!el('#drop .folder-choice')"):
                break
            QTest.qWait(35)
        self.js("input('#folderSearch','宏达门禁')")
        self.html("click('.source-row[data-source=pdf] .take-source');input('#folderQuery','宏达门禁')")
        self.pair('file',{'query':('#folderQuery','#folderSearch')},True)
        self.assertTrue(self.js("return !!el('.folder-choice.focused')"))
        self.js("click('.folder-choice.focused')")
        # File identity checks run asynchronously. Prove that the import
        # actually committed before inspecting a different editor.
        for _ in range(120):
            if self.js("return drop.hidden && !quickActive"):
                break
            QTest.qWait(30)
        self.assertTrue(self.js("return drop.hidden && !quickActive"),
                        self.js("return [quickActive, drop.hidden, el('.folder-status')?.innerText]"))
        self.assertTrue(self.flush())
        self.assertTrue(any(self.store.references.source(row['sourceRef']) == original
                            for row in self.store.data['items'] if row.get('sourceRef')))
        self.assertEqual(original.read_bytes(),b'%PDF-synthetic')
        self.assertFalse(list((root/'宏达科技'/'门禁').iterdir()))
        self.js("detail(items.find(v=>v.id===2));input('#edit','模拟修改内容');click('#dismiss')")
        QTest.qWait(230)
        self.snap('draft')
        self.js("click('#draftGuard [data-act=draft-discard]');click('#pin');click('[data-reading=large]');menu.hidden=true")
        QTest.qWait(350)
        self.snap('large')
        (self.directory/'geometry.json').write_text(
            json.dumps(self.measurements,indent=2,ensure_ascii=False),encoding='utf-8')
        for name in ('floating','library','tasks','import','image','file'):
            pair=self.measurements[name]
            html,desktop=pair['prototype'],pair['desktop']
            target = DESIGN['quick']['#shelf'] if name in ('import','image','file') else html['frame']
            for i in (2,3):
                self.assertLessEqual(abs(target[i]-desktop['frame'][i]),1,(name,i))
            for key,button in desktop['controls'].items():
                self.assertTrue(button['hit'],(name,key,button))
                if key in ('input','body','collect','data','tasks','todo','star'):
                    self.assertEqual(button['font'],html['controls'][key]['font'],(name,key))
                if name=='import':
                    selector = ('#drop .fsearch input' if key=='query' else
                                f'#drop [data-purpose="{PURPOSE_TARGETS[key]}"]')
                    for a,b in zip(button['rect'],DESIGN['quick'][selector]):
                        self.assertLessEqual(abs(a-b),2,(name,key,button))



if __name__=='__main__':
    PanelComparison.directory=Path(sys.argv[1]).resolve()
    PanelComparison.directory.mkdir(parents=True,exist_ok=False)
    unittest.main(argv=[sys.argv[0]],verbosity=2)
