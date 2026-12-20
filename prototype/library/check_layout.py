"""Geometry checks for management layouts, docked screens and import windows."""
from __future__ import annotations
from check import Library,Stage,Qt,QApplication,QTest,HERE
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import argparse

SIZES=((320,520),(360,680),(390,844),(500,625),(629,680),(743,680),(752,610),
       (816,710),(986,720),(1008,675),(1024,768),(1080,800),(1280,720),(1440,900),(1920,1080))


class Layout(Library):
    def bounds(self,label,selectors):
        failures = self.js("""
          const failures=[];
          if(document.documentElement.scrollWidth>innerWidth+1)failures.push('document');
          for (const n of nodes(%r)){
            const r=n.getBoundingClientRect();
            if(r.x<-1||r.right>innerWidth+1||r.y<-.5||r.bottom>innerHeight+1||
                r.width<5||r.height<5||(n.clientWidth>0&&n.scrollWidth>n.clientWidth+2))
              failures.push([n.id||n.className||n.tagName,[r.x,r.y,r.width,r.height].map(Math.round),
                             n.scrollWidth,n.clientWidth]);
          }
          return failures.slice(0,7);
        """%selectors)
        if failures:
            raise AssertionError((label,failures))
        self.passed+=1

    def tap(self,selector):
        self.js(f"one({selector!r}).click();")
        QTest.qWait(55)

    def viewport(self,w,h):
        key=f'{w}x{h}'
        self.stage.ready(w,h)
        QTest.qWait(100)
        self.tap('[data-nav="all"]')
        for mode in ['list','grid','columns']:
            self.tap(f'#manager [data-view="{mode}"]')
            if mode=='columns':
                self.tap('#columns [data-column-id="38"]')
            self.bounds(key+' '+mode,'#lab,#titlebar,#manager,#items,#headings,#preview,#side,#columns,.catalogueHead,#statusLine,.views,#listing,.searchBox,.pathControls')
            self.check(key+' data visible in '+mode, """
                items.length>0 && (state.view!=='grid'||items.every(n=>n.querySelector('.tilePicture').clientHeight>85))
            """)
        self.tap('#manager [data-view="list"]')
        if self.js("return !shown('#preview')"):
            self.tap('#togglePreview')
            self.check(key+' details drawer', "shown('#preview') && one('#preview').clientWidth>210")
            self.bounds(key+' inspector','#preview,.previewActions')
            self.tap('#railShade')
        if self.js("return !shown('#side')"):
            self.tap('#sidebarToggle')
            self.check(key+' folders drawer',"shown('#side') && one('#side').clientWidth>175")
            self.bounds(key+' project panel','#side,#smart,#tree,.sideFoot')
            self.tap('#railShade')
        self.tap('#dockManager')
        QTest.qWait(240)
        self.bounds(key+' edge','#desktop,#sourceApp,#edgeTab,#edgeTab i,#edgeTab b,#deskHint,#entryModes,#sourceTabs')
        self.tap('#launchCapture')
        for mode in ['type','wheel','columns']:
            self.tap(f'#capture [data-mode="{mode}"]')
            self.bounds(key+' '+mode,'#capture,.cap-head,.cap-bottom,#capChoices,#capColumns,#capWheel,#capHub,.cap-spoke,.cap-status,.cap-input,.cap-modes')
            self.check(key+' hit area '+mode, """
                opened && !manager && state.state==='edge' &&
                nodes('#capWheel [data-spoke]').every(n=>{
                  const r=n.getBoundingClientRect();
                  return n.contains(document.elementFromPoint(r.left+r.width/2,r.top+r.height/2));
                })
            """)
        self.tap('#capture [data-mode=type]')
        before=self.js("return query.getBoundingClientRect().top")
        for term in ('宏达商务','宏达商物','宏达法务'):
            self.input('#capQuery',term)
            self.check(key+' stable search position '+term, """
                Math.abs(query.getBoundingClientRect().top-%f)<1.5 &&
                one('#capture').clientHeight<400 &&
                one('#capture').clientHeight>=one('#capture').scrollHeight-2 &&
                (shown('#capCreate')||nodes('#capture [data-pick]').length>0)
            """%before)
        self.tap('#capCancel')
        self.tap('#edgeTab')
        QTest.qWait(230)
        print(key,self.passed,'passed',flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('html',type=Path,nargs='?',default=HERE/'index.html')
    args=parser.parse_args()
    with TemporaryDirectory(prefix='Shanji-Layout-') as folder:
        os.environ.update(LOCALAPPDATA=folder,APPDATA=folder,TEMP=folder,TMP=folder)
        app=QApplication([])
        stage=Stage(args.html,1440,900,offscreen=True)
        try:
            demo=Layout(stage)
            for w,h in SIZES:
                demo.viewport(w,h)
            stage.assert_clean()
            print(demo.passed,'layout checks passed')
        finally:
            stage.close()
            app.processEvents()


if __name__=='__main__':
    main()
