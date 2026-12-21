"""Verify annotation copies, modal preservation, search scope and geometry."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from check import HERE,QApplication,Qt,QTest,Stage,Library
from check_interactions import Interaction,QEvent,QPoint


class Feedback(Interaction):
    def __init__(self,stage,work):
        super().__init__(stage)
        self.work=work
        self.downloads=[]
        def save(request):
            path=work/(str(len(self.downloads))+Path(request.downloadFileName()).suffix)
            request.setDownloadDirectory(str(work))
            request.setDownloadFileName(path.name)
            self.downloads.append((request,path))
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

    def mark(self,selector,comment):
        x,y,w,h=self.js("const b=one("+json.dumps(selector)+").getBoundingClientRect();return [b.x,b.y,b.width,b.height].map(Math.round)")
        self.point(QEvent.MouseButtonPress,QPoint(x+1,y+1))
        self.slide(QPoint(x+1,y+1),QPoint(x+w-2,y+h-2))
        self.input('.sjr-text',comment)
        self.key(Qt.Key_Return)
        self.check('new pin','nodes(".sjr-pin").length>0')

    def locate(self,index):
        self.click('.sjr-list')
        self.js("nodes('.sjr-item')["+str(index)+"].querySelector('button').click()")
        self.check("locate another window", "shown('.sjr-editor')")

    def finish(self):
        self.click('.sjr-editor .sjr-close')
        self.click('.sjr-bar .sjr-primary')

    def exercise(self):
        self.click('#annotate')
        self.mark('.searchBox','搜索框标注 · </script> <b>文本</b> $&')
        self.click('.sjr-bar .sjr-primary')
        self.click('#workScene')
        self.input('#draft','UNSENT_370')
        self.click('#launchCapture')
        self.input('#capQuery','宏达商物')
        self.click('#annotate')
        self.mark('.cap-input','导入输入框')
        self.click('.sjr-bar .sjr-primary')
        self.click('#capCancel')
        self.click('#showManager')
        self.click('#preview .previewActions button:nth-child(2)')
        self.input('#editNote','NOTE_PRIVATE_319')
        self.click('#annotate')
        self.locate(1)
        self.check('review a capture while editing a record','!manager && opened && query.value==="宏达商物"')
        self.finish()
        self.check('editing form restored intact',"""
            manager && !opened && shown('#editNote') && one('#editNote').value==='NOTE_PRIVATE_319'
        """)
        self.click('#formSheet .primary')
        self.click('#launchCapture')
        self.input('#capQuery','恒大')
        self.key(Qt.Key_Tab)
        self.input('#capQuery','法务XYZ')
        self.click('#capture [data-purpose="待办"]')
        self.click('#annotate')
        self.locate(0)
        self.finish()
        self.check("locked customer is retained", """
          opened && query.value==='法务XYZ' && text(one('#capScope')).includes('恒大') &&
          text(one('#capCreate')).includes('恒大电子') &&
          one('#capture [data-purpose="待办"]').getAttribute('aria-pressed')==='true'
        """)
        self.key(Qt.Key_Return)
        self.check('typed name becomes a child of the right customer',"""
          !opened && text(one('#notice')).includes('恒大电子 / 法务XYZ')
        """)
        self.click('#launchCapture')
        self.input('#capQuery','hdsw')
        self.key(Qt.Key_Down)
        active=self.js("return one('#capture [aria-selected=true]').dataset.pick")
        self.click('#annotate')
        self.locate(0)
        self.finish()
        self.check("keyboard selection is retained","opened && query.value==='hdsw' && one('#capture [aria-selected=true]').dataset.pick==="+json.dumps(active))
        self.click('#annotate')
        self.click('.sjr-list')
        first=self.receive('.sjr-copy')
        sidecar=self.receive('.sjr-download')
        for path in [first,sidecar]:
            data=path.read_text(encoding='utf-8')
            assert all(secret not in data for secret in ['NOTE_PRIVATE_319','UNSENT_370','法务XYZ'])
        assert '</script> <b>文本</b>' not in first.read_text(encoding='utf-8')
        payload=json.loads(sidecar.read_text(encoding='utf-8'))
        assert payload['format']=='shanji-library-review' and len(payload['notes'])==2
        assert [n['target'] for n in payload['notes']]==['资料库搜索','导入分类搜索框']
        print('OK HTML and JSON preserve opinions only')
        self.passed+=1
        new=Stage(first,1280,800,offscreen=True)
        try:
            w=self.work/'copy'
            w.mkdir()
            second=Feedback(new,w)
            second.check('reopen with original fixture and two annotations',"""
              manager&&!opened && total===24 && nodes('.sjr-item').length===2 &&
              !one('.sjr-opinion b') && text(one('.sjr-opinion')).includes('<b>文本</b>')
            """)
            second.js("nodes('.sjr-item')[1].querySelector('button').click()")
            second.check("restore capture in new copy", """
              !manager && opened && query.value==='宏达商物' && shown('.sjr-editor')
            """)
            for width in (390,1024,1440):
                new.ready(width,780)
                QTest.qWait(170)
                second.check('annotation anchor '+str(width),"""
                  (()=>{const x=one('.sjr-box').getBoundingClientRect(),y=one('.cap-input').getBoundingClientRect();
                  return ['top','left','right','bottom'].every(k=>Math.abs(x[k]-y[k])<7);})()
                """)
            second.input('.sjr-text','第二轮修订')
            second.click('.sjr-editor .sjr-primary')
            next_page=second.receive('.sjr-save-page')
            other=Stage(next_page,1366,800,offscreen=True)
            try:
                check=Library(other)
                check.check("second annotated copy remains functional", """
                  nodes('.sjr-item').length===2 && text(one('.sjr-index')).includes('第二轮修订')
                """)
                self.passed+=check.passed
                other.assert_clean()
            finally:
                other.close()
            self.passed+=second.passed
            new.assert_clean()
        finally:
            new.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('html',type=Path,nargs='?',default=HERE/'index.html')
    args=parser.parse_args()
    with TemporaryDirectory(prefix='Shanji-Notes-') as folder:
        os.environ.update(LOCALAPPDATA=folder,APPDATA=folder,TEMP=folder,TMP=folder)
        app=QApplication([])
        stage=Stage(args.html,1440,900,offscreen=True)
        try:
            demo=Feedback(stage,Path(folder))
            demo.exercise()
            stage.assert_clean()
            print(demo.passed,'review checks passed')
        finally:
            stage.close()
            app.processEvents()


if __name__=='__main__':
    main()
