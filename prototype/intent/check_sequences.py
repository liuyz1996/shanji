"""Guard the silent desk, shared key settings, annotations and compact layouts."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from check_intent import HERE, QApplication, Intent, Qt, QTest, Stage
from check_review import Feedback
from check_interactions import Interaction, QEvent
from PySide6.QtCore import QUrl
from PySide6.QtTest import QSignalSpy

SIZES = [(320,520),(360,680),(390,780),(470,660),(590,660),(760,740),
         (788,655),(822,740),(991,687),(1024,768),(1280,720),(1440,900),(1920,1080)]


class Sessions(Feedback, Intent):
    def reload(self):
        signal=QSignalSpy(self.stage.view.loadFinished)
        self.stage.view.reload()
        assert signal.wait(20000) and signal.at(0)[0]
        self.stage.ready(1440,900)

    def setup(self):
        self.initial = self.js('return total')
        self.click('#keySettings')
        self.events("tap('Alt');tap('Alt')")
        self.check('pressing two times inside settings only tests the key', """
          !opened && one('#keyTest').dataset.status==='passed' && total===24
        """)
        self.events("down('Alt');key('keydown','a',{altKey:true,code:'KeyA'});key('keyup','a');up('Alt')")
        self.check("no legacy Alt+A inside settings", "shown('#keyPanel')&&!shown('#wxStage')")
        self.click('[data-bind-key=Shift]')
        self.click('[data-bind-mode=hold]')
        self.events("key('keydown','Shift',{shiftKey:true}); key('keydown','Tab',{shiftKey:true})")
        QTest.qWait(560)
        self.events("key('keyup','Tab',{shiftKey:true});up('Shift')")
        self.check('Shift+Tab not reported as hold', "one('#keyTest').dataset.status!=='passed' && !opened")
        self.click('#keyCancel')
        self.check('settings cancel preserves original key', "state.bind==='Alt' && state.method==='double'")
        self.click('#keySettings')
        self.js("one('#fnKey').value='F8';one('#fnKey').dispatchEvent(new Event('change'))")
        self.click('#keyApply')
        self.reload()
        self.check('function key persists on same path', "state.bind==='F8' && state.method==='double'")
        self.copy_sample(0)
        self.key(Qt.Key_F8)
        self.key(Qt.Key_F8)
        self.expect_picker('configured F key opens picker', "volts(one('#capText'))")
        self.cancel()
        self.click('#keySettings')
        self.click('[data-bind-key=Alt]')
        self.click('#keyApply')

    def silent_work(self):
        self.click('#wechatShot')
        self.click('#wxDone')
        self.idle("no new entry after simulated screenshot")
        self.js("one('#draft').focus()")
        self.events("""
          window.cancelledPaste=!one('#draft').dispatchEvent(new KeyboardEvent('keydown',
            {key:'v',code:'KeyV',ctrlKey:true,cancelable:true,bubbles:true}));
          key('keyup','v',{ctrlKey:true});
        """)
        self.check('document paste uses the demo image and never opens a picker',
                   "window.cancelledPaste && shown('#docInsert img') && !opened && total===24")
        self.events("tap('Alt');tap('Alt')")
        self.check('the same image can still be explicitly collected after pasting', """
          opened && one('#capShot').src===one('#docInsert img').src &&
          document.activeElement===query && total===24
        """)
        self.cancel()
        self.click('#docInsert button')
        self.js("const d=one('#draft');d.focus();d.setSelectionRange(0,7);window.expected=d.value.slice(0,7)")
        self.events("key('keydown','c',{ctrlKey:true});key('keyup','c',{ctrlKey:true})")
        self.check('local Ctrl+C replaces the slot only', "text(one('#clipTray')).includes(window.expected) && !opened && total===24")
        self.js("const d=one('#draft');d.focus();d.setSelectionRange(d.value.length,d.value.length)")
        self.events("key('keydown','v',{ctrlKey:true});key('keyup','v',{ctrlKey:true})")
        self.check('pasting text never collects it', "one('#draft').value.endsWith(window.expected) && total===24 && !opened")
        self.copy_sample(5)
        self.js("const d=one('#draft');d.focus();d.setSelectionRange(0,7);d.dispatchEvent(new Event('select'))")
        self.gesture_target('#draft')
        self.check('real in-page Alt + left-click respects draft selection',
                   "opened && one('#capText').textContent===window.expected")
        self.cancel()
        self.check('target import restores draft range and leaves source unchanged', """
          document.activeElement===one('#draft') && one('#draft').selectionEnd===7 &&
          text(one('#clipTray')).includes('测试报告')
        """)
        self.gesture_target('[data-sample="0"] .sampleText')
        self.check('same keyboard modifier applies to a different message',
                   "opened && volts(one('#capText')) && !one('#capText').textContent.includes('测试报告')")
        self.cancel()
        self.events("tap('Alt')")
        self.check('target click was not the first half of a double tap', "!opened")
        QTest.qWait(410)
        self.hit_button('#tryKey')
        self.hit_button('#tryKey')
        self.expect_picker('onscreen two-tap simulator', "text(one('#capText')).includes('测试报告')")
        self.input('#capQuery','宏达商物')
        self.key(Qt.Key_Tab)
        self.check('Tab accepts fuzzy match without storing', "opened && total===24 && !shown('#capCreate')")
        self.key(Qt.Key_Return)
        self.check('explicit confirmation saves once', "total===25 && !opened && text(one('#notice')).includes('商务')")
        self.click('#undo')
        self.check('one undo removes one entry', 'total===24')
        self.click('#clipClear')
        self.events("tap('Alt');tap('Alt')")
        self.check('empty slot never uses stale data', "total===24 && !opened && text(one('#notice')).includes('空')")
        self.reload()

    def gesture_target(self, selector):
        surface=self.stage.view.focusProxy()
        QTest.keyPress(surface,Qt.Key_Alt)
        self.point(QEvent.MouseButtonPress,self.spot(selector),True)
        self.point(QEvent.MouseButtonRelease,self.spot(selector),True)
        QTest.keyRelease(surface,Qt.Key_Alt)
        QTest.qWait(100)

    def hit_button(self, selector):
        QTest.mouseClick(self.stage.view.focusProxy(),Qt.LeftButton,Qt.NoModifier,self.spot(selector))
        QTest.qWait(45)

    def notes(self):
        self.click('#keySettings')
        self.click('[data-bind-key=Control]')
        self.click('[data-bind-mode=hold]')
        self.click('#annotate')
        self.mark('#keyTest','这里试按同一个键')
        self.click('.sjr-bar .sjr-primary')
        self.click('#keyCancel')
        self.input('#draft','DO_NOT_STORE_SAMPLE_923')
        self.click('#wechatShot')
        self.click('#wxDone')
        self.events("tap('Alt');tap('Alt')")
        self.input('#capQuery','宏达商务')
        self.click('#annotate')
        self.mark('#capShot','此时才收集')
        self.click('.sjr-list')
        notes=self.receive('.sjr-download')
        page=self.receive('.sjr-copy')
        data=json.loads(notes.read_text(encoding='utf8'))
        assert len(data['notes'])==2 and data['format']=='shanji-intent-review'
        for path in [notes,page]:
            content=path.read_text(encoding='utf8')
            assert 'DO_NOT_STORE_SAMPLE_923' not in content
            assert self.js("return one('#capShot').src") not in content
        self.passed+=1
        print('OK exports do not carry custom drafts or captured pixels')
        self.js("nodes('.sjr-item')[0].querySelector('button').click()")
        self.check('locate annotated settings', """
          shown('#keyPanel') && one('[data-bind-mode=hold]').getAttribute('aria-pressed')==='true'
          && one('[data-bind-key=Control]').getAttribute('aria-pressed')==='true'
        """)
        self.finish()
        self.check('review exit restores query and active key', """
          opened && query.value==='宏达商务' && state.bind==='Alt' && state.method==='double'
        """)
        self.cancel()
        self.reload()
        self.check('only key preference and feedback restored', """
          !opened && total===24 && one('#annotate [data-count]').textContent==='2' &&
          one('#clipClear').hidden && !JSON.stringify(localStorage).includes('DO_NOT_STORE_SAMPLE_923')
        """)
        other=Stage(page,1240,800,offscreen=True)
        try:
            check=Interaction(other)
            check.check('portable review opens at key settings', "shown('#keyPanel') && nodes('.sjr-item').length===2")
            check.js("nodes('.sjr-item')[1].querySelector('button').click()")
            check.check('screenshot note locates saved geometry', """
              shown('#capShot') && one('#capShot').naturalWidth===1200 &&
              query.value==='宏达商务' && shown('.sjr-editor')
            """)
            self.passed+=check.passed
            other.assert_clean()
        finally:
            other.close()
            QApplication.processEvents()

    def layout(self):
        self.copy_sample(7)
        for width,height in SIZES:
            self.stage.ready(width,height)
            self.check(f'{width} simple desktop fits', """
              one('#lab').scrollWidth<=innerWidth+1 && nodes('#keySettings,#deskHint,#clipTray,#wechatShot,#sourceApp,#tryKey')
                .every(n=>{const r=n.getBoundingClientRect();return r.left>=-1 && r.right<=innerWidth+1 &&
                   r.bottom<=innerHeight+1 && n.clientWidth>=n.scrollWidth-2 &&
                   n.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))})
            """)
            self.click('#keySettings')
            self.check(f'{width} settings are contained', """
              nodes('#keyPanel,#keyApply,#keyTest,.settingsBody,.keySet,#fnKey').every(n=>
              n.clientWidth>=n.scrollWidth-2 && n.getBoundingClientRect().right<=innerWidth+1)
            """)
            self.click('#keyClose')
            self.events("tap('Alt');tap('Alt')")
            self.check(f'{width} floating picker fits', """
              opened && !shown('.cap-modes') && query===document.activeElement &&
              nodes('#capture,#capQuery,#capChoices,.cap-bottom').every(n=> {
                const r=n.getBoundingClientRect();return r.left>=-1&&r.right<=innerWidth+1&&r.bottom<=innerHeight+1
              })
            """)
            self.key(Qt.Key_Escape)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('html',nargs='?',type=Path,default=HERE/'index.html')
    args=parser.parse_args()
    if not args.html.is_file():parser.error('missing HTML')
    with TemporaryDirectory(prefix='ShanjiIntentFlow-') as folder:
        os.environ.update(LOCALAPPDATA=folder,APPDATA=folder,TEMP=folder,TMP=folder)
        app=QApplication([])
        stage=Stage(args.html,1440,900,offscreen=True)
        try:
            check=Sessions(stage,Path(folder))
            check.setup()
            check.silent_work()
            check.notes()
            check.layout()
            stage.assert_clean()
            print(check.passed,'extended checks passed')
        finally:
            stage.close()
            app.processEvents()


if __name__=='__main__':main()
