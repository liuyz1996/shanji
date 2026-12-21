"""Image and snip previews, using synthetic items and an isolated WebEngine view."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from check_intent import HERE, QApplication, Qt, QTest, Stage
from check_sequences import Sessions, SIZES
from check_interactions import Interaction, QEvent


class Preview(Sessions):
    def run_cases(self):
        self.initial = self.js("return total")
        self.copy_sample(10)
        self.events("tap('Alt');tap('Alt')")
        self.expect_picker("PNG preview for copied lamp", """
          shown('#mediaThumb') && one('#capShot').naturalWidth>0 &&
          one('#capShot').src===one('#clipArt img').src &&
          text(one('.mediaType')).includes('图片') && text(one('#capText')).includes('.png')
        """)
        self.cancel()
        self.point_at(12, 'Alt')
        self.expect_picker("direct selection takes precedence over previous clipboard", """
          one('#capShot').src===one('[data-sample="12"] img').src &&
          one('#capShot').src!==one('#clipArt img').src &&
          text(one('#capFrom')).includes('仅关联原件') && text(one('#capText')).includes('.jpg')
        """)
        self.input('#capQuery','宏达商务')
        self.click('[data-purpose="收藏"]')
        self.hit_button('#mediaThumb')
        self.check('large image without implicit submit', """
          shown('#mediaLarge') && one('#mediaLarge img').src===one('#capShot').src &&
          document.activeElement===one('#mediaLarge') && total===24
        """)
        self.key(Qt.Key_Escape)
        self.check('zoom returns to search with project and purpose intact', """
          opened && !shown('#mediaLarge') && query===document.activeElement &&
          query.value==='宏达商务' && one('[data-purpose="收藏"]').getAttribute('aria-pressed')==='true'
        """)
        self.key(Qt.Key_Return)
        self.check('one matching thumbnail in the existing confirmation', """
          total===25 && !opened && shown('#notice img') && text(one('#notice')).includes('已收藏图片') &&
          one('#notice img').src===one('[data-sample="12"] img').src
        """)
        self.click('#jump')
        self.check('same photo and file association in details', """
          manager && shown('#preview .previewArt img') && shown('#preview .fileBadge') &&
          one('#preview .previewArt img').src===one('[data-sample="12"] img').src &&
          text(one('#preview')).includes('商务')
        """)
        self.js("one('#items').focus()")
        QTest.keyClick(self.stage.view.focusProxy(),Qt.Key_Z,Qt.ControlModifier)
        self.check("undo removes the one newly imported photo and clears the preview",
                   "total===24 && !one('#notice img')")
        self.click('#workScene')
        self.click('#wechatShot')
        bounds=self.js("const b=one('#wxCrop').getBoundingClientRect();return [b.x,b.y,b.width,b.height]")
        from PySide6.QtCore import QPoint
        x,y,w,h=bounds
        a=QPoint(round(x+.23*w),round(y+.12*h))
        b=QPoint(round(x+.73*w),round(y+.84*h))
        self.point(QEvent.MouseButtonPress,a)
        self.slide(a,b)
        self.click('#wxDone')
        self.idle("completing a screenshot still never opens the project picker")
        self.click('#pasteClip')
        self.check('pasting a screenshot is quiet', "shown('#docInsert img') && !opened && total===24")
        self.events("tap('Alt');tap('Alt')")
        self.expect_picker("only the cropped screenshot is displayed", """
          text(one('.mediaType')).includes('微信截图') && one('#capShot').src===one('#docInsert img').src &&
          Math.abs(one('#capShot').naturalWidth-600)<10 && Math.abs(one('#capShot').naturalHeight-454)<10 &&
          text(one('.mediaMeta')).includes(String(one('#capShot').naturalWidth))
        """)
        self.click('#mediaThumb')
        self.hit_button('#mediaLarge')
        self.check('a second click dismisses zoom', "opened && !shown('#mediaLarge') && query===document.activeElement")
        self.cancel()
        self.copy_sample(12)
        self.gesture_target('#docInsert img')
        self.expect_picker('the pasted screenshot survives another clipboard change', """
            one('#capShot').src===one('#docInsert img').src && one('#capShot').src!==one('#clipArt img').src
        """)
        self.cancel()
        self.events("tap('Alt');tap('Alt')")
        self.expect_picker('clipboard can still collect the board', """
            one('#capShot').src===one('#clipArt img').src && text(one('#capText')).includes('12V')
        """)
        for width,height in SIZES:
            self.stage.ready(width,height)
            self.check(f"{width}: thumbnail and controls visible", """
              shown('#mediaThumb') && getComputedStyle(one('#capShot')).objectFit==='contain' &&
              one('#capture').scrollHeight<=one('#capture').clientHeight+2 &&
              nodes('#mediaThumb,#capShot,#capQuery,#capCancel,.cap-bottom').every(n=>{
                const r=n.getBoundingClientRect();
                return r.x>=-1&&r.y>=-1&&r.right<=innerWidth+1&&r.bottom<=innerHeight+1;
              }) && one('#mediaThumb').clientWidth>=80 && one('#mediaThumb').clientHeight>=54
            """)
        self.stage.ready(1280,800)
        self.click('#annotate')
        self.mark('#mediaThumb','确认图片')
        self.click('.sjr-list')
        sidecar=json.loads(self.receive('.sjr-download').read_text(encoding='utf8'))
        assert sidecar['notes'][0]['target']=='图片缩略图'
        assert 'data:image/' not in json.dumps(sidecar)
        self.passed+=1
        print("OK review records the thumbnail location, not image data")
        page=self.receive('.sjr-copy')
        other=Stage(page,1080,740,offscreen=True)
        try:
            probe=Interaction(other)
            probe.check("can locate a photo from a portable review", """
              opened && shown('.sjr-index') && shown('.sjr-pin') &&
              one('#capShot').src===one('[data-sample="12"] img').src
            """)
            self.passed+=probe.passed
            other.assert_clean()
        finally:
            other.close()
            QApplication.processEvents()
        self.click('.sjr-close')
        self.click('.sjr-bar .sjr-primary')
        self.cancel()
        for index in [0,7]:
            self.point_at(index, 'Alt')
            self.expect_picker('text and PDF never inherit a previous preview', """
              !shown('#mediaThumb') && !shown('#capShot') && !one('#capShot').hasAttribute('src') &&
              !one('#mediaLarge img').hasAttribute('src') && shown('.cap-mark')
            """)
            self.cancel()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('html',nargs='?',type=Path,default=HERE/'index.html')
    args=parser.parse_args()
    with TemporaryDirectory(prefix='ShanjiPreview-') as folder:
        os.environ.update(LOCALAPPDATA=folder,APPDATA=folder,TEMP=folder,TMP=folder)
        app=QApplication([])
        page=Stage(args.html,1440,900,offscreen=True)
        try:
            probe=Preview(page,Path(folder))
            probe.run_cases()
            page.assert_clean()
            print(probe.passed,'media checks passed')
        finally:
            page.close()
            app.processEvents()


if __name__=='__main__':main()
