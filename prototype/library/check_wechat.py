"""WeChat screenshot handoff in the offline demo, using synthetic inputs only."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from check import HERE, QApplication, QPoint, QTest, Qt, Stage
from check_interactions import Interaction, QEvent
from check_review import Feedback


class WeChat(Feedback):
    def hit(self, selector):
        point = self.spot(selector)
        self.check(f"reachable {selector}", f"""
          one({json.dumps(selector)}).contains(document.elementFromPoint({point.x()},{point.y()}))
        """)
        QTest.mouseClick(self.stage.view.focusProxy(), Qt.LeftButton, Qt.NoModifier, point)
        QTest.qWait(130)

    def start(self):
        self.hit("#wechatShot")
        self.check("selector opens before importer", f"""
          shown('#wxStage[data-phase="select"]') && shown('#wxCrop') && shown('#wxDone')
          && shown('#wxCancel') && !opened && total==={self.initial}
        """)

    def finish_shot(self, keyboard=False):
        if keyboard:
            self.key(Qt.Key_Return)
        else:
            self.hit("#wxDone")
        self.check("screenshot hands off without extra click or premature save", f"""
          opened && total==={self.initial} && visible(query) && !query.value &&
          document.activeElement===query && shown('img#capShot') &&
          one('#capShot').complete && one('#capShot').naturalWidth>0 &&
          nodes('#capture [data-pick]').length>0
        """)

    def no_save(self):
        self.check("cancel leaves no capture or side effect",
                   f"!opened && !shown('#wxStage') && total==={self.initial}")

    def cancellation(self):
        self.start()
        self.hit("#wxCancel")
        self.no_save()
        self.start()
        self.key(Qt.Key_Escape)
        self.no_save()
        self.start()
        self.finish_shot(keyboard=True)
        self.check("default image is the full nonblank schematic", """
          (() => {
            const img=one('#capShot');
            if(img.naturalWidth!==1200 || img.naturalHeight!==630) return false;
            const canvas=document.createElement('canvas');
            canvas.width=96;canvas.height=50;
            const ctx=canvas.getContext('2d');
            ctx.drawImage(img,0,0,96,50);
            const pixels=ctx.getImageData(0,0,96,50).data;
            const shades=new Set();
            for(let i=0;i<pixels.length;i+=4)if(pixels[i+3])shades.add(pixels[i]);
            return shades.size>10;
          })()
        """)
        self.key(Qt.Key_Escape)
        self.no_save()
        self.start()
        self.finish_shot()
        self.input('#capQuery', '宏达商务')
        outside = self.js("""
          const r=one('#stage').getBoundingClientRect();
          for(const x of [r.left+8,r.right-8])for(const y of [r.top+8,r.bottom-8]){
            const n=document.elementFromPoint(x,y);
            if(n && !n.closest('#capture,button,input,textarea,[role=button]'))return [x,y].map(Math.round);
          }
        """)
        if not outside:
            raise AssertionError("No outside blank area on large desktop")
        QTest.mouseClick(self.stage.view.focusProxy(), Qt.LeftButton,
                         Qt.NoModifier, QPoint(*outside))
        QTest.qWait(180)
        self.no_save()

    def assign(self):
        self.input('#capQuery', '宏达商务')
        self.check("project match shown before commit", """
          nodes('#capture [data-pick]').some(n=>text(n).includes('宏达') && text(n).includes('商务'))
        """)
        self.key(Qt.Key_Return)
        self.check("Enter creates exactly one record in the chosen project", f"""
          !opened && total==={self.initial+1} && shown('#jump') &&
          text(one('#notice')).includes('宏达') && text(one('#notice')).includes('商务')
        """)

    def crop_and_return(self):
        self.click("#workScene")
        self.js("""
          const d=one('#draft'); d.focus();
          d.value='青禾方案评审内容。'.repeat(130);
          d.setSelectionRange(128,139);d.scrollTop=218;
          d.dispatchEvent(new Event('select'));
          window.demoDraft=[d.value,d.selectionStart,d.selectionEnd,d.scrollTop];
        """)
        self.start()
        x, y, w, h = self.js("""
          const r=one('#wxCrop').getBoundingClientRect();
          return [r.left,r.top,r.width,r.height];
        """)
        start = QPoint(round(x+w*.25), round(y+h*.25))
        end = QPoint(round(x+w*.75), round(y+h*.75))
        self.point(QEvent.MouseButtonPress, start)
        self.slide(start, end)
        self.check("drag alone never captures", f"!opened && total==={self.initial}")
        self.finish_shot()
        self.check("middle half of each axis is cropped", """
          Math.abs(one('#capShot').naturalWidth-600)<=8 &&
          Math.abs(one('#capShot').naturalHeight-315)<=8
        """)
        self.js("""
          window.demoImage = img=>{
            const c=document.createElement('canvas');
            c.width=img.naturalWidth;c.height=img.naturalHeight;
            c.getContext('2d').drawImage(img,0,0);
            return c.toDataURL();
          };
          window.demoCrop=demoImage(one('#capShot'));
        """)
        self.assign()
        self.check("draft focus, content, selection and scroll survive", """
          (()=>{const d=one('#draft'),old=window.demoDraft;
          return !manager && document.activeElement===d && d.value===old[0] &&
            d.selectionStart===old[1] && d.selectionEnd===old[2] && Math.abs(d.scrollTop-old[3])<2;})()
        """)
        self.click("#jump")
        self.check("manager opens the same pixels with source and project", """
          (()=>{const p=one('#preview'),img=one('#preview .previewArt img');
            return manager && visible(img) && img.complete && img.naturalWidth &&
              ['宏达','商务','微信','截图'].every(s=>text(p).includes(s)) &&
              demoImage(img)===window.demoCrop;})()
        """)
        self.js("one('#items').focus()")
        QTest.keyClick(self.stage.view.focusProxy(), Qt.Key_Z, Qt.ControlModifier)
        self.check("undo after viewing removes the capture", f"total==={self.initial}")

    def integration(self):
        self.click('#launchCapture')
        self.input('#capQuery','还没输入完')
        self.hit('#wechatShot')
        self.check('ordinary import draft survives the simulation button',
                   "opened && !shown('#wxStage') && !shown('#capShot') && query.value==='还没输入完'")
        self.key(Qt.Key_Escape)
        self.click('#workScene')
        self.click('[data-capture-mode=wheel]')
        self.start()
        self.finish_shot()
        self.input('#capQuery','宏达商物')
        self.key(Qt.Key_Tab)
        self.check('Tab accepts spelling without committing', f"""
          opened && !shown('#capCreate') && total==={self.initial} && query.value.includes('商务')
        """)
        self.key(Qt.Key_Return)
        self.check('normal interaction preference is preserved', f"""
          total==={self.initial+1} && state.mode==='wheel' && text(one('#notice')).includes('商务')
        """)
        self.click('#undo')
        self.start()
        self.finish_shot()
        self.input('#capQuery','宏达商物')
        self.key(Qt.Key_Return)
        self.check('Enter alone creates the literal project', f"""
          !opened && total==={self.initial+1} && text(one('#notice')).includes('商物')
        """)
        self.click('#undo')
        self.start()
        self.finish_shot()
        self.click('[data-purpose="待办"]')
        self.hit('#capture [data-pick="7"]')
        self.check('click adds one screenshot as a task', f"""
          !opened && total==={self.initial+1} && text(one('#notice')).includes('待办')
        """)
        self.click('#undo')
        self.click('[data-capture-mode=type]')
        self.start()
        self.hit('#showManager')
        self.check('switching windows exits the screenshot selection', "manager && !shown('#wxStage')")
        self.click('#workScene')
        self.js("""
          const d=one('#draft'); d.focus();d.value='青禾照明评审，稍后确认。'.repeat(220);
          d.setSelectionRange(2,8);d.scrollTop=310;d.dispatchEvent(new Event('scroll'));
          window.oldDoc=[d.selectionStart,d.selectionEnd,d.scrollTop,d.clientWidth];
        """)
        self.start()
        self.check('no document reflow at the same width', "one('#draft').clientWidth===oldDoc[3]")
        self.stage.ready(1100,760)
        self.finish_shot()
        self.key(Qt.Key_Escape)
        self.check('the original cursor and independent scroll offset return after resizing', """
          (()=>{const d=one('#draft');return document.activeElement===d &&
            d.selectionStart===oldDoc[0]&&d.selectionEnd===oldDoc[1]&&Math.abs(d.scrollTop-oldDoc[2])<2;})()
        """)
        self.stage.ready(1440,900)
        self.click('#showManager')

    def feedback_roundtrip(self):
        self.start()
        r=self.js("const r=one('#wxCrop').getBoundingClientRect();return [r.left,r.top,r.width,r.height]")
        a=QPoint(round(r[0]+r[2]*.9),round(r[1]+r[3]*.9))
        b=QPoint(round(r[0]+r[2]*.12),round(r[1]+r[3]*.16))
        self.point(QEvent.MouseButtonPress,a)
        self.slide(a,b)
        self.check('reverse drag selects a partial crop', "!one('#wxReset').disabled")
        self.hit('#wxReset')
        self.check('reset restores the whole schematic',
                   "one('#wxSize').textContent==='1200 × 630' && one('#wxReset').disabled")
        self.point(QEvent.MouseButtonPress,a)
        self.slide(a,b)
        dimensions=self.js("return one('#wxSize').textContent")
        self.click('#annotate')
        self.mark('#wxCrop','裁剪范围')
        self.click('.sjr-bar .sjr-primary')
        self.finish_shot(keyboard=True)
        self.input('#capQuery','宏达商务')
        self.check('picture is well within the size policy', """
          one('#capShot').src.startsWith('data:image/png;base64,') &&
          one('#capShot').src.length<1333333 && text(one('#capFrom')).includes('微信截图')
        """)
        self.click('#annotate')
        self.mark('#capShot','缩略图')
        self.click('.sjr-list')
        copy = self.receive('.sjr-copy')
        notes = self.receive('.sjr-download')
        for path in (copy, notes):
            raw=path.read_text(encoding='utf8')
            assert self.js("return one('#capShot').src") not in raw
            assert '青禾照明评审，稍后确认。' not in raw
        self.passed+=1
        print('OK feedback carries fixture geometry, no captured pixels or user draft')
        self.js("nodes('.sjr-item')[0].querySelector('button').click()")
        self.check('review goes from project choice back to the same selection', f"""
            shown('#wxStage[data-phase=select]') && !opened && shown('.sjr-editor') &&
            one('#wxSize').textContent==={json.dumps(dimensions)}
        """)
        self.finish()
        self.check('exit returns to the in-progress picker', """
          opened && shown('#capShot') && document.activeElement===query && query.value==='宏达商务'
        """)
        self.key(Qt.Key_Escape)
        self.no_save()
        other=Stage(copy,1280,800,offscreen=True)
        try:
            replay=Interaction(other)
            replay.check('review copy starts on the annotated crop', f"""
              shown('#wxStage[data-phase=select]') && !opened && nodes('.sjr-item').length===2 &&
              one('#wxSize').textContent==={json.dumps(dimensions)}
            """)
            replay.js("nodes('.sjr-item')[1].querySelector('button').click()")
            replay.check('replayed picker renders the same cropped fixture', f"""
              opened && shown('.sjr-editor') && shown('#capShot') &&
              text(one('#capFrom')).includes({json.dumps(dimensions)}) && query.value==='宏达商务' &&
              one('#capShot').naturalWidth>0 && total==={self.initial}
            """)
            other.assert_clean()
            self.passed+=replay.passed
        finally:
            other.close()
            QApplication.processEvents()

    def edge_and_compact(self):
        self.click("#dockManager")
        self.check("manager docked", "state.state==='edge' && shown('#edgeTab') && !manager")
        self.start()
        self.finish_shot()
        self.assign()
        self.check("accepting from edge does not force manager open",
                   "state.state==='edge' && shown('#edgeTab') && !manager")
        self.click("#undo")
        self.check("undo while docked", f"!manager && total==={self.initial}")
        self.click("#showManager")
        QTest.qWait(250)
        for width, height in [(390,780),(320,520)]:
            self.stage.ready(width, height)
            self.bounds("entry", ["#wechatShot", "#lab"])
            self.start()
            self.bounds("crop", ["#wxCrop", "#wxDone", "#wxCancel"])
            self.finish_shot()
            self.bounds("picker", ["#capture", "#capShot", "#capQuery", "#capCancel"])
            self.key(Qt.Key_Escape)
            self.no_save()

    def bounds(self, label, selectors):
        self.check("compact " + label, f"""
          document.documentElement.scrollWidth<=innerWidth+1 &&
          {json.dumps(selectors)}.every(s=>{{
            const n=one(s);if(!visible(n))return false;
            const r=n.getBoundingClientRect();
            return r.left>=-1 && r.top>=-1 && r.right<=innerWidth+1 &&
              r.bottom<=innerHeight+1 && r.width>=5 && r.height>=5;
          }})
        """)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("html", type=Path, nargs="?", default=HERE / "index.html")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="Shanji-Wechat-") as folder:
        os.environ.update(LOCALAPPDATA=folder, APPDATA=folder, TEMP=folder, TMP=folder)
        app = QApplication([])
        stage = Stage(args.html, 1440, 900, offscreen=True)
        try:
            probe = WeChat(stage, Path(folder))
            probe.initial = probe.js("return total")
            probe.cancellation()
            probe.crop_and_return()
            probe.integration()
            probe.feedback_roundtrip()
            probe.edge_and_compact()
            stage.assert_clean()
            print(probe.passed, "WeChat checks passed")
        finally:
            stage.close()
            app.processEvents()


if __name__ == "__main__":
    main()
