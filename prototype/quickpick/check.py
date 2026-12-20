"""Offline acceptance checks for the 50-project picker, using synthetic events only."""
import argparse
import json
import os
from pathlib import Path
import tempfile

from PySide6.QtCore import QEvent, QPoint, QPointF, Qt, QUrl
from PySide6.QtGui import QInputMethodEvent, QMouseEvent
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineSettings
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication


HELPERS = r"""
const $=s=>document.querySelector(s), all=s=>Array.from(document.querySelectorAll(s));
const tap=s=>$(s).click();
const visible=n=>!!(n && n.getClientRects().length && getComputedStyle(n).visibility!=='hidden');
const rows=()=>all('#results [data-pick]').filter(visible);
const selected=()=>rows().find(r=>r.getAttribute('aria-selected')==='true');
const create=()=>visible($('#create'));
const capture=()=>tap('[data-capture="0"]');
const open=()=>!$('#picker').hidden && visible($('#picker'));
const state=(n,total=50)=>Number(document.body.dataset.saved)===n &&
  Number(document.body.dataset.total)===total;
const text=n=>n.textContent.replace(/\s/g,'');
const find=v=>{
  const field=$('#query'); field.value=v;
  field.dispatchEvent(new Event('input',{bubbles:true}));
};
const key=(name,more={})=>$('#query').dispatchEvent(new KeyboardEvent(
  'keydown',{bubbles:true,cancelable:true,key:name,code:name,...more}));
const hd=()=>rows().some(n=>text(n).includes('宏达科技')) &&
  rows().some(n=>text(n).includes('恒大电子'));
const target=()=>rows().length===1 && text(rows()[0]).includes('宏达科技') &&
  text(rows()[0]).includes('智能控制器') && !create();
const needle='临时评审甲乙';
"""


class Probe:
    def __init__(self, html):
        self.tests = 0
        self.view = QWebEngineView()
        self.profile = QWebEngineProfile(self.view)
        self.page = QWebEnginePage(self.profile, self.view)
        self.view.setPage(self.page)
        self.page.settings().setAttribute(
            QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, False
        )
        self.view.setWindowFlag(Qt.WindowTransparentForInput, True)
        self.view.setAttribute(Qt.WA_ShowWithoutActivating)
        self.view.setWindowOpacity(0)
        self.view.resize(1280, 800)
        loaded = QSignalSpy(self.view.loadFinished)
        self.view.show()
        self.view.load(QUrl.fromLocalFile(str(html.resolve())))
        assert loaded.wait(15000) and loaded.at(0)[0], "Offline page did not load"
        QTest.qWait(300)

    def js(self, body):
        reply = []
        script = """JSON.stringify((()=>{""" + HELPERS + """
        try {return {value:(()=>{""" + body + """})()}}
        catch(error) {return {error:String(error),stack:error.stack}}
        })())"""
        self.page.runJavaScript(script, 0, reply.append)
        for _ in range(200):
            QTest.qWait(10)
            if reply:
                break
        assert reply and reply[0], "No response from test page"
        info = json.loads(reply[0])
        assert 'error' not in info, info
        return info.get('value')

    def check(self, name, body):
        if self.js(body) is not True:
            snapshot = self.js("""
              return {open:open(),saved:document.body.dataset.saved,total:document.body.dataset.total,
                query:$('#query')?.value,create:create(),focus:document.activeElement.id,
                shown:rows().map(n=>text(n).slice(0,50))};
            """)
            raise AssertionError((name, snapshot))
        self.tests += 1
        print("OK", name, flush=True)

    def reopen(self):
        self.js("capture()")
        QTest.qWait(125)
        self.check("refocus and clear", """
          return open() && !$('#query').value && document.activeElement===$('#query');
        """)

    def search(self):
        self.check("50 projects and 6 distinct shortcuts", """
          return open() && document.activeElement===$('#query') && text($('#quote')).includes('12V')
            && rows().length===6 && new Set(rows().map(n=>n.dataset.pick)).size===6
            && state(0) && !create();
        """)
        self.check("initials and case", """
          find('hd');
          if (!hd() || create()) return false;
          const ids=rows().map(n=>n.dataset.pick);
          find('HD');
          return hd() && !create() && JSON.stringify(ids)===JSON.stringify(rows().map(n=>n.dataset.pick));
        """)
        self.check("arrow keys", """
          const [first,second]=rows();
          key('ArrowDown');
          if (selected()?.dataset.pick!==second.dataset.pick) return false;
          key('ArrowUp');
          return selected()?.dataset.pick===first.dataset.pick;
        """)
        self.check("numeric project code", """
          find('018');return rows().some(n=>text(n).includes('018')) && !create();
        """)
        self.check("multiple fragments, reversed order and Chinese", """
          return ['hd kz','kz hd','宏达 控制','  HD   kz  '].every(v=>{find(v);return target()});
        """)
        self.check("Enter files to existing project without creating abbreviation", """
          find('hd kz');key('Enter');return $('#picker').hidden && state(1);
        """)
        self.js("tap('#openLog')")
        QTest.qWait(150)
        self.check("record has correct quote and destination", """
          const entries=all('#log [data-record]');
          return visible($('#log')) && entries.length===1 &&
            ['智能控制器','12V'].every(part=>text(entries[0]).includes(part));
        """)
        self.js("tap('#logClose')")

    def create(self):
        self.reopen()
        self.check("no match offers exact name", """
          find(needle);
          return create() && !rows().length && text($('#create')).includes(needle) && state(1);
        """)
        self.check("IME and held key cannot submit", """
          for (const opts of [{isComposing:true},{keyCode:229},{repeat:true}]) {
            key('Enter',opts);
            if (!open() || !state(1)) return false;
          }
          return create();
        """)
        self.check("one Enter creates and files exactly once", """
          key('Enter'); key('Enter',{repeat:true});
          return $('#picker').hidden && state(2,51);
        """)
        self.reopen()
        self.check("new destination found without duplicate", """
          find(needle);
          return !create() && rows().length===1 && text(rows()[0]).includes(needle);
        """)
        self.check("reuse destination", """
          key('Enter');return state(3,51) && $('#picker').hidden;
        """)
        self.check("undo only most recent use", "tap('#undo');return state(2,51)")
        self.reopen()
        self.check("safe literal category name", """
          const value='模拟<em>小组</em>&甲';
          find(value);
          if (!create() || !text($('#create')).includes(value) || $('#create em')) return false;
          key('Enter');return state(3,52) && $('#picker').hidden;
        """)
        self.check("undo new category and record together", "tap('#undo');return state(2,51)")

    def cancel_and_resize(self):
        for label, dismiss in [('Escape', "key('Escape')"), ('cancel', "tap('#cancel')"),
                               ('outside click', "tap('#outside')")]:
            self.reopen()
            self.check("cancel via "+label, """
              find('新项目未确认');
            """ + dismiss + "; return $('#picker').hidden && state(2,51)")
        self.reopen()
        self.check("whitespace never becomes a new category", """
          find('   '); return !create() && new Set(rows().map(n=>n.dataset.pick)).size===6;
        """)
        for width in (1366, 1024, 820, 768, 480, 390, 360, 320):
            self.view.resize(width, 800)
            QTest.qWait(135)
            self.check(f"fit {width}px", """
              for (const value of ['', 'hd', '新建测试分类'.repeat(6)]) {
                find(value);
                const panel=$('#picker'), box=panel.getBoundingClientRect();
                if (document.documentElement.scrollWidth>innerWidth+1 ||
                    panel.clientWidth+1<panel.scrollWidth || box.left < -1 || box.right>innerWidth+1)
                  return false;
              }
              return open() && state(2,51);
            """)

    def workflows(self):
        self.view.resize(1280, 800)
        QTest.qWait(160)
        self.js("tap('#doReset')")
        self.check("all projects selectable, unique codes", """
          tap('#results .group button');
          const list=rows();
          const codes=new Set(list.map(row=>row.querySelector('.num').textContent));
          return list.length===50 && codes.size===50 && !create();
        """)
        self.check("pin replacement keeps three distinct recent choices", """
          tap('#results .group button');tap('#editPins');
          const first=$('#pin-0');
          first.selectedIndex=3;first.dispatchEvent(new Event('change'));
          tap('#savePins');
          return rows().length===6 && new Set(rows().map(r=>r.dataset.pick)).size===6
            && rows()[0].textContent.includes('北辰科技');
        """)
        self.check("IME composition protects input, explicit click after spaces", """
          $('#query').dispatchEvent(new CompositionEvent('compositionstart',{bubbles:true}));
          find(needle);key('Enter');
          if (!open() || !state(0))return false;
          $('#query').dispatchEvent(new CompositionEvent('compositionend',{bubbles:true}));
          find('   ');key('Enter');if(!open()||!state(0))return false;
          rows()[1].click();return !open()&&state(1);
        """)
        self.js("tap('#doReset');tap('[data-tab=doc]')")
        QTest.qWait(80)
        self.js(r"""
          const d=$('#draft');d.value=Array.from({length:100},(_,i)=>'文档 '+i+' 采用12V供电。').join('\n');
          d.dispatchEvent(new Event('input'));
          const i=d.value.indexOf('12V',d.value.indexOf('文档 54 '));
          d.focus();d.setSelectionRange(i,i+3);
          d.scrollTop=54*parseFloat(getComputedStyle(d).lineHeight);
          d.dispatchEvent(new Event('scroll'));
          window.__draftCheck=[d.value,d.selectionStart,d.selectionEnd,d.scrollTop];
          tap('.draft .primary');
        """)
        self.check("only highlighted draft text is captured", "return $('#quote').textContent==='12V'")
        self.js("key('Escape')")
        QTest.qWait(140)
        resume = """
          const d=$('#draft'),[value,start,end,top]=window.__draftCheck;
          return !!d && document.activeElement===d && d.value===value &&
            d.selectionStart===start && d.selectionEnd===end && top>500 && Math.abs(d.scrollTop-top)<=1;
        """
        self.check("resume long document after cancelling",resume)
        self.js("tap('[data-tab=chat]');capture();find('hd kz');key('Enter')")
        QTest.qWait(150)
        self.check("A document retains position after a B message",resume)
        self.js("tap('#openLog');tap('.history-actions button');find(needle);key('Enter')")
        QTest.qWait(150)
        self.check("move without duplicating, undo removes new empty destination", """
          if(!state(1,51)||!text($('#logList')).includes(needle))return false;
          tap('#logUndo');
          return state(1) && text($('#logList')).includes('智能控制器');
        """)
        self.check("mail and file captures remain distinct", """
          tap('#logClose');tap('[data-tab=mail]');tap('[data-capture="4"]');
          find('北辰 电源');key('Enter');
          tap('[data-tab=file]');tap('[data-capture="7"]');find('北辰 电源');key('Enter');
          tap('#openLog');const log=text($('#logList'));
          return state(3)&&log.includes('邮件')&&log.includes('文件关联')&&log.includes('微信');
        """)
        self.check("filter by project", """
          const select=$('#logFilter');
          select.selectedIndex=1;select.dispatchEvent(new Event('change'));
          return all('#logList [data-record]').length===2&&!text($('#logList')).includes('微信');
        """)
        self.js("tap('#logClose');tap('#reset');tap('#doReset')")
        QTest.qWait(100)
        self.check("full demo reset", "return state(0)&&open()&&rows().length===6")

    def pointer(self, phase, point, mods=Qt.NoModifier):
        target=self.view.focusProxy()
        move=phase==QEvent.MouseMove
        buttons=Qt.NoButton if phase==QEvent.MouseButtonRelease else Qt.LeftButton
        mouse=QMouseEvent(phase,QPointF(point),QPointF(target.mapToGlobal(point)),
                          Qt.NoButton if move else Qt.LeftButton,buttons,mods)
        QApplication.sendEvent(target, mouse)
        QTest.qWait(75)

    def tap(self, selector, mods=Qt.NoModifier):
        pos=self.js("""
          const target=$(%s),b=target.getBoundingClientRect();
          const x=Math.round(b.x+b.width/2),y=Math.round(b.y+b.height/2);
          if(!target.contains(document.elementFromPoint(x,y)))throw Error('Not clickable');
          return [x,y];
        """ % json.dumps(selector))
        self.pointer(QEvent.MouseButtonPress,QPoint(*pos),mods)
        self.pointer(QEvent.MouseButtonRelease,QPoint(*pos),mods)

    def actual_input(self):
        self.tap('#cancel')
        x1,x2,y=self.js("""
          const n=$('[data-capture="0"] .excerpt').firstChild;
          const range=document.createRange(),i=n.textContent.indexOf('12V');
          range.setStart(n,i);range.setEnd(n,i+3);
          const b=range.getBoundingClientRect();
          return [Math.round(b.left+1),Math.round(b.right-1),Math.round(b.top+b.height/2)];
        """)
        self.pointer(QEvent.MouseButtonPress,QPoint(x1,y))
        for t in range(1,6):
            self.pointer(QEvent.MouseMove,QPoint(round(x1+(x2-x1)*t/5),y))
        self.pointer(QEvent.MouseButtonRelease,QPoint(x2,y))
        self.check("Qt selection grabs just the three characters", """
          return open() && $('#quote').textContent==='12V' && document.activeElement===$('#query');
        """)
        self.tap('.excerpt .chosen', Qt.AltModifier)
        self.check("Alt click after selecting keeps only the chosen words", """
          return open() && $('#quote').textContent==='12V' && document.activeElement===$('#query');
        """)
        self.tap('[data-capture="0"]')
        self.check("plain click can switch back to the entire message", """
          return open() && $('#quote').textContent===$('[data-capture="0"] .excerpt').textContent
            && $('#quote').textContent.includes('24V');
        """)
        self.tap('#cancel')
        self.tap('[data-capture="0"]',Qt.AltModifier)
        self.check("Qt Alt click focuses query", "return open()&&document.activeElement===$('#query')")
        target=self.view.focusProxy()
        QTest.keyClicks(target,"hd kz")
        QTest.qWait(200)
        self.check("actual key input", "return target() && $('#query').value==='hd kz'")
        QTest.keyClick(target,Qt.Key_Return)
        QTest.qWait(170)
        self.check("actual Enter closes panel", "return state(1)&&!open()")
        self.tap('#undo')
        self.check("actual undo", "return state(0)")
        self.tap('[data-capture="1"]')
        event=QInputMethodEvent()
        event.setCommitString('模拟客户甲乙')
        QApplication.sendEvent(self.view.focusProxy(),event)
        QTest.qWait(160)
        self.check("input method commit leaves name pending", "return create()&&state(0)")
        QTest.keyClick(self.view.focusProxy(),Qt.Key_Return)
        QTest.qWait(160)
        self.check("actual Enter creates and captures once", "return !open()&&state(1,51)")
        self.tap('#openLog')
        self.check("correct customer and message", """
          return text($('#logList')).includes('模拟客户甲乙') && text($('#logList')).includes('照明样板');
        """)
        self.tap('#logClose')


def main():
    with tempfile.TemporaryDirectory(prefix='ShanjiQuickPick-') as folder:
        os.environ.update(LOCALAPPDATA=folder, APPDATA=folder)
        app = QApplication([])
        parser = argparse.ArgumentParser()
        parser.add_argument('html', nargs='?', type=Path, default=Path(__file__).with_name("index.html"))
        probe = Probe(parser.parse_args().html)
        try:
            probe.search()
            probe.create()
            probe.cancel_and_resize()
            probe.workflows()
            probe.actual_input()
            print(probe.tests, "checks passed")
        finally:
            probe.view.close()
            app.processEvents()


if __name__ == '__main__':
    main()
