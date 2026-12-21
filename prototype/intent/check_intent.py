"""Exercise the shared collection key with only local sample data and offscreen events."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "library"))
from check import QApplication, QTest, Qt, Stage  # noqa: E402
from check_interactions import Interaction  # noqa: E402


# Dispatch on the focused element so handlers on that element, document and window
# see the same sequence. Never send system-wide input or consult a real clipboard.
KEYS = """
function key(type,key,flags={}) {
  const code=['Control','Alt','Shift'].includes(key)?key+'Left':'Key'+key.toUpperCase();
  (document.activeElement||document.body).dispatchEvent(
    new KeyboardEvent(type,{key,code,cancelable:true,bubbles:true,...flags}));
}
function down(k) {key('keydown',k,{[k==='Control'?'ctrlKey':'altKey']:true})}
function up(k) {key('keyup',k)}
function tap(k) {down(k);up(k)}
"""


class Intent(Interaction):
    def events(self, code):
        self.js(KEYS + code)
        QTest.qWait(65)

    def idle(self, name):
        self.check(name, f"""
          !opened && !manager && !shown('#message') && shown('#desktop') &&
          total==={self.initial}
        """)

    def copy_sample(self, index):
        button = f'#samples [data-sample="{index}"] .sampleCopy'
        previous = self.js("return one('#clipTray').textContent")
        self.click(button)
        self.idle(f"sample {index} copies silently")
        self.check("only the demo tray changes", f"""
          one('#clipTray').textContent.trim().length>0 &&
          one('#clipTray').textContent!=={json.dumps(previous)}
        """)

    def expect_picker(self, name, content):
        self.check(name, f"""
          opened && !manager && query===document.activeElement && !query.value &&
          total==={self.initial} && ({content})
        """)

    def cancel(self):
        self.key(Qt.Key_Escape)
        self.check("cancel without saving", f"!opened && !manager && total==={self.initial}")

    def point_at(self, index, key):
        selector = f'#samples [data-sample="{index}"] .sampleText'
        self.js(f"one({json.dumps(selector)}).scrollIntoView({{block:'nearest'}})")
        QTest.qWait(75)
        self.events(f"""
          const target=one({json.dumps(selector)}), rect=target.getBoundingClientRect();
          const k={json.dumps(key)};
          const props={{button:0,buttons:1,bubbles:true,cancelable:true,
            clientX:rect.left+rect.width/2,clientY:rect.top+rect.height/2,
            pointerId:1,pointerType:'mouse',isPrimary:true,altKey:k==='Alt',ctrlKey:k==='Control'}};
          down(k);
          target.dispatchEvent(new PointerEvent('pointerdown',props));
          target.dispatchEvent(new PointerEvent('pointerup',{{...props,buttons:0}}));
          target.dispatchEvent(new MouseEvent('click',{{...props,buttons:0}}));
          up(k);
        """)

    def ordinary_work(self):
        self.initial = self.js("return total")
        self.idle("desktop opens without manager or picker")
        self.copy_sample(0)
        self.events("tap('Alt')")
        QTest.qWait(440)
        self.idle("a single tap never imports")
        self.events("""
          tap('Alt'); down('Alt');
          key('keydown','z',{altKey:true}); key('keyup','z',{altKey:true});
          up('Alt');
        """)
        self.idle("a modified chord cancels the sequence")
        self.events("tap('Alt');window.dispatchEvent(new Event('blur'));tap('Alt')")
        self.idle("two taps separated by focus loss cannot import")
        QTest.qWait(440)
        self.events("down('Alt');key('keydown','Alt',{altKey:true,repeat:true});up('Alt')")
        self.idle("keyboard auto-repeat is not a double tap")
        QTest.qWait(440)

        # A real Qt key pair is targeted directly at this test web view.
        receiver = self.stage.view.focusProxy()
        for _ in range(2):
            QTest.keyClick(receiver, Qt.Key_Alt)
            QTest.qWait(65)
        self.expect_picker("two Qt Alt taps collect the current message",
                           "volts(one('#capText')) && !shown('#capShot')")
        self.cancel()
        self.events("tap('Alt');tap('Alt')")
        self.expect_picker("same clipboard can be explicitly requested again",
                           "volts(one('#capText'))")
        self.cancel()
        for sample, token in [(5, '测试报告'), (7, '.pdf'), (10, '.png')]:
            self.copy_sample(sample)
            self.events("tap('Alt');tap('Alt')")
            self.expect_picker(f"same key picks the latest sample {sample}",
                               f"text(one('#capture')).includes({json.dumps(token)})")
            self.cancel()

    def direct_and_capture(self):
        self.point_at(0, 'Alt')
        self.expect_picker("Alt plus left click prefers pointed text over the copied file",
                           "volts(one('#capText')) && !text(one('#capture')).includes('.png')")
        self.cancel()
        self.events("tap('Alt');tap('Alt')")
        self.expect_picker("pointing leaves the clipboard intact",
                           "text(one('#capture')).includes('.png')")
        self.cancel()
        previous = self.js("return one('#clipTray').textContent")
        self.click('#wechatShot')
        self.click('#wxDone')
        self.check("finishing a snip updates the demo clipboard", f"""
          !shown('#wxStage') && one('#clipTray').textContent!=={json.dumps(previous)}
        """)
        self.idle("no prompt after screenshot")
        self.events("tap('Alt');tap('Alt')")
        self.expect_picker("explicit collection opens screenshot preview", """
          shown('img#capShot') && one('#capShot').complete &&
          one('#capShot').naturalWidth>0 && one('#capShot').naturalHeight>0
        """)
        self.input('#capQuery', '宏达商务')
        self.key(Qt.Key_Return)
        self.check("save exactly once", f"""
          !opened && !manager && total==={self.initial+1} && shown('#jump') && shown('#undo') &&
          text(one('#notice')).includes('商务')
        """)
        self.click('#jump')
        self.check("inspect captured record", """
          manager && shown('#preview .previewArt img') &&
          ['微信','截图','商务'].every(word=>text(one('#preview')).includes(word))
        """)
        self.js("one('#items').focus()")
        QTest.keyClick(self.stage.view.focusProxy(), Qt.Key_Z, Qt.ControlModifier)
        self.check("undo removes just this capture", f"total==={self.initial}")
        self.click('#workScene')

    def custom_key(self):
        self.click('#keySettings')
        for field, value in [('key', 'Control'), ('mode', 'hold')]:
            self.click(f'#keyPanel [data-bind-{field}="{value}"]')
        self.click('#keyApply')
        self.check("settings applied", "!shown('#keyPanel') && !opened")
        self.click('#samples [data-sample="5"] .sampleCopy')
        self.events("tap('Alt');tap('Alt')")
        self.check("old shortcut is inactive", "!opened")
        self.events("tap('Control');tap('Control')")
        self.check("short taps do nothing in hold mode", "!opened")
        self.events("down('Control');key('keydown','c',{ctrlKey:true})")
        QTest.qWait(580)
        self.events("key('keyup','c',{ctrlKey:true});up('Control')")
        self.check("ordinary Ctrl+C held past the threshold is ignored", "!opened")
        self.events("down('Control')")
        QTest.qWait(580)
        self.check("hold waits for release", "!opened")
        self.events("up('Control')")
        self.expect_picker("holding Control collects mail", "text(one('#capture')).includes('测试报告')")
        self.cancel()
        self.point_at(0, 'Control')
        self.expect_picker("the same Control key works with left click", "volts(one('#capText'))")
        self.cancel()

    def compact(self):
        for width, height in [(390, 780), (320, 520)]:
            self.stage.ready(width, height)
            self.check(f"{width}px settings accessible", """
              shown('#keySettings') && document.documentElement.scrollWidth<=innerWidth+1
            """)
            self.click('#keySettings')
            self.check("key panel inside screen", """
              (()=>{const r=one('#keyPanel').getBoundingClientRect();return shown('#keyApply') &&
                r.left>=-1 && r.top>=-1 && r.right<=innerWidth+1 && r.bottom<=innerHeight+1})()
            """)
            self.click('#keyApply')
            self.events("down('Control')")
            QTest.qWait(580)
            self.events("up('Control')")
            self.check("picker and search fit", """
              opened && query===document.activeElement && ['#capQuery','#capture','#capCancel'].every(s=>{
                const r=one(s).getBoundingClientRect();return r.left>=-1 && r.right<=innerWidth+1 &&
                  r.top>=-1 && r.bottom<=innerHeight+1 && r.width>12})
            """)
            self.cancel()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("html", nargs="?", type=Path, default=HERE / "index.html")
    args = parser.parse_args()
    if not args.html.is_file():
        parser.error(f"Missing prototype: {args.html}")
    with TemporaryDirectory(prefix="Shanji-Intent-") as temp:
        os.environ.update(TEMP=temp, TMP=temp, APPDATA=temp, LOCALAPPDATA=temp)
        app = QApplication([])
        stage = Stage(args.html, 1440, 900, offscreen=True)
        try:
            probe = Intent(stage)
            probe.ordinary_work()
            probe.direct_and_capture()
            probe.custom_key()
            probe.compact()
            stage.assert_clean()
            print(probe.passed, "intent checks passed", flush=True)
        finally:
            stage.close()
            app.processEvents()


if __name__ == "__main__":
    main()
