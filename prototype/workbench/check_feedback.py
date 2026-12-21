"""Verify annotations, private draft exclusion and offline HTML handoff end to end."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import tempfile
from time import monotonic

from check import HERE, QApplication, Qt, QTest, Stage, Workbench
from PySide6.QtCore import QEvent, QPoint, QPointF
from PySide6.QtGui import QMouseEvent


class Feedback(Workbench):
    def __init__(self,stage,work):
        super().__init__(stage)
        self.work=work
        self.downloads=[]
        def save(request):
            target=work/(str(len(self.downloads))+Path(request.downloadFileName()).suffix)
            request.setDownloadDirectory(str(work))
            request.setDownloadFileName(target.name)
            self.downloads.append((request,target))
            request.accept()
        stage.page.profile().downloadRequested.connect(save)
        self.save_callback=save

    def receive(self,selector):
        before=len(self.downloads)
        self.click(selector)
        end=monotonic()+12
        while monotonic()<end:
            if len(self.downloads)>before and self.downloads[-1][0].isFinished():
                return self.downloads[-1][1]
            QTest.qWait(25)
        raise AssertionError('No download for '+selector)

    def pointer(self, phase, point, mods=Qt.NoModifier):
        target=self.stage.view.focusProxy()
        event=QMouseEvent(phase,QPointF(point),QPointF(target.mapToGlobal(point)),
                          Qt.NoButton if phase==QEvent.MouseMove else Qt.LeftButton,
                          Qt.NoButton if phase==QEvent.MouseButtonRelease else Qt.LeftButton,mods)
        QApplication.sendEvent(target,event)
        QTest.qWait(80)

    def mark(self, selector, comment, point=False):
        x,y,w,h=self.js("const b=one("+json.dumps(selector)+").getBoundingClientRect();return [b.x,b.y,b.width,b.height].map(Math.round)")
        start=QPoint(x+int(w*.5),y+int(h*.5)) if point else QPoint(x+1,y+1)
        stop=start if point else QPoint(x+w-2,y+h-2)
        self.pointer(QEvent.MouseButtonPress,start)
        if not point:
            self.pointer(QEvent.MouseMove,stop)
        self.pointer(QEvent.MouseButtonRelease,stop)
        self.check("pointer brings up the comment editor","visible(one('.sjr-text')) && one('.sjr-text')===document.activeElement")
        self.js("const field=one('.sjr-text');field.value="+json.dumps(comment)+";field.dispatchEvent(new Event('input'))")
        self.key(Qt.Key_Return)

    def download_roundtrip(self):
        self.js("""one('#draft').value='DRAFT_PRIVATE_918';
          one('#draft').dispatchEvent(new Event('input'))""")
        self.search('PRIVATE_CATEGORY_214')
        self.key(Qt.Key_Return)
        self.capture()
        self.search('宏达商物')
        self.click('#annotate')
        self.mark('#searchbox','搜索框能否紧凑一点')
        self.check('mark stored without collecting',"count(1,51) && all('.sjr-pin').length===1 && visible(one('.sjr-box'))")
        self.click('.sjr-bar .sjr-primary')
        self.click('#variantB')
        self.click('#annotate')
        self.mark('#pickHead','评审原文 </script><b>abc</b> $& 能否显示',True)
        self.click('.sjr-list')
        self.check('both comments appear as plain text',"""
          all('.sjr-item').length===2 && one('.sjr-index').textContent.includes('分类搜索框') &&
          !one('.sjr-opinion b') && one('.sjr-index').textContent.includes('<b>abc</b>')
        """)
        notes=self.receive('.sjr-download')
        page=self.receive('.sjr-copy')
        exported=json.loads(notes.read_text(encoding='utf8'))
        assert [n['context']['variant'] for n in exported['notes']]==['A','B']
        assert exported['notes'][0]['target']=='分类搜索框'
        assert exported['notes'][0]['anchor']['label']=='分类搜索框'
        assert exported['notes'][1]['anchor']['label']=='原话预览'
        assert exported['notes'][0]['region']['w']>0 and exported['notes'][1]['region']['w']==0
        for file in [notes,page]:
            text=file.read_text(encoding='utf8')
            assert not any(s in text for s in ('DRAFT_PRIVATE_918','PRIVATE_CATEGORY_214'))
        assert '</script><b>abc</b>' not in page.read_text(encoding='utf8')
        print('OK JSON and HTML exclude draft and custom classification')
        self.passed+=1
        reopened=Stage(page,1280,800,offscreen=True)
        try:
            preview=Feedback(reopened,self.work/'reopen')
            preview.work.mkdir()
            preview.check("self-contained reopening shows two comments", """
              state.variant==='A' && count(0) && query.value==='宏达商物' && visible(one('.sjr-index')) &&
              all('.sjr-item').length===2 && !one('.sjr-opinion b') && visible(one('.sjr-pin'))
            """)
            for width,height in [(390,800),(1024,700),(1440,900)]:
                reopened.ready(width,height)
                QTest.qWait(140)
                preview.check(f"component anchor follows search field at {width}px", """
                  (()=>{const rect=one('#searchbox').getBoundingClientRect(),box=one('.sjr-box').getBoundingClientRect();
                    return ['top','bottom','left','right'].every(k=>Math.abs(rect[k]-box[k])<6)})()
                """)
            preview.js("""all('.sjr-item')[1].querySelector('button').click()""")
            QTest.qWait(150)
            preview.check("locate the second variant", """
              state.variant==='B' && visible(one('.sjr-editor')) &&
              one('.sjr-text').value.includes('</script><b>abc</b>') && all('.sjr-pin').length===1
            """)
            preview.js("""const f=one('.sjr-text');f.value='第二轮意见';f.dispatchEvent(new Event('input'))""")
            reopened.ready(720,760)
            QTest.qWait(140)
            preview.check("active comment editor survives resizing",
              """document.activeElement===one('.sjr-text') && one('.sjr-text').value==='第二轮意见'""")
            preview.click('.sjr-editor .sjr-primary')
            preview.click('.sjr-list')
            second=preview.receive('.sjr-copy')
            again=Stage(second,768,800,offscreen=True)
            try:
                another=Workbench(again)
                another.check("saved copies can be reviewed again without duplicate notes", """
                  all('.sjr-item').length===2 && one('.sjr-index').textContent.includes('第二轮意见') &&
                  !one('.sjr-index').textContent.includes('abc')
                """)
                another.click('.sjr-index .sjr-close')
                another.click('.sjr-pin')
                another.click('.sjr-editor .sjr-remove')
                another.click('.sjr-editor .sjr-remove')
                another.check('deleting one annotation preserves the other',"one('#annotate [data-count]').textContent==='1'")
                self.passed+=another.passed
                again.assert_clean()
            finally:
                again.close()
            self.passed+=preview.passed
            reopened.assert_clean()
        finally:
            reopened.close()
        self.import_json(exported)
        self.check("re-import is deduplicated", "all('.sjr-item').length===2 && one('.sjr-status').textContent.includes('已合并 0 条')")
        self.import_json({'format':'unknown','notes':[]})
        self.check("unsupported JSON does not change notes", "all('.sjr-item').length===2 && one('.sjr-status').textContent.includes('未导入')")
        self.click('.sjr-index .sjr-close')
        self.click('.sjr-bar .sjr-primary')
        self.check("review exit preserves pending work", "query.value==='宏达商物' && count(1,51) && one('#draft').value==='DRAFT_PRIVATE_918'")

    def check_browser_cache(self):
        from PySide6.QtTest import QSignalSpy
        marker=QSignalSpy(self.stage.view.loadFinished)
        self.stage.view.reload()
        if not marker.wait(20000) or not marker.at(0)[0]:
            raise AssertionError('could not reload the review page')
        self.stage.ready(1280,800)
        self.check('review count restored; workspace starts clean', """
          count(0,50) && !visible(one('.sjr-layer')) &&
          one('#annotate [data-count]').textContent==='2' &&
          !/DRAFT_PRIVATE_918|PRIVATE_CATEGORY_214/.test(JSON.stringify(localStorage))
        """)
        self.click('#annotate [data-count]')
        self.check('counter opens the saved feedback without reimporting', """
          all('.sjr-item').length===2 && one('.sjr-opinion').textContent.includes('紧凑一点')
        """)
        self.click('.sjr-item button')
        self.check('reloaded note goes back to its search field', """
          visible(one('.sjr-editor')) && visible(one('.sjr-box')) && query.value==='宏达商物'
        """)

    def import_json(self,payload):
        self.js("""const dt=new DataTransfer(),f=one('.sjr-file');
          dt.items.add(new File([JSON.stringify(%s)],'review.json',{type:'application/json'}));
          f.files=dt.files;f.dispatchEvent(new Event('change'));"""%json.dumps(payload))
        QTest.qWait(200)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('html',nargs='?',type=Path,default=HERE/'index.html')
    args=parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='Shanji-Comments-') as folder:
        os.environ.update(LOCALAPPDATA=folder,APPDATA=folder)
        app=QApplication([])
        stage=Stage(args.html,1280,800,offscreen=True)
        try:
            probe=Feedback(stage,Path(folder))
            probe.download_roundtrip()
            probe.check_browser_cache()
            stage.assert_clean()
            print(probe.passed,'annotation checks passed')
        finally:
            stage.close()
            app.processEvents()


if __name__=='__main__':
    main()
