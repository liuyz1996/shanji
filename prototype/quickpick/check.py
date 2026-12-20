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
const pathOf=n=>n?.getAttribute('aria-label') || '';
const belongs=(n,client,child='')=>pathOf(n).includes(client) && pathOf(n).includes(child);
const only=(client,child)=>rows().length===1 && belongs(selected(),client,child) && !create();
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

    def hierarchy(self):
        self.check("client search includes parent and all its own children", """
          tap('#results .group button');
          const ids=rows().filter(n=>belongs(n,'宏达科技')).map(n=>n.dataset.pick);
          find('宏');find('宏达');
          return !create() && belongs(selected(),'宏达科技') &&
            rows().length===ids.length && rows().every(n=>ids.includes(n.dataset.pick)) &&
            ['商务','门禁','智能控制器'].every(name=>rows().some(n=>belongs(n,'宏达科技',name)));
        """)
        parent = self.js("return selected().dataset.pick")
        self.check("third character narrows, fourth targets the requested customer", """
          find('宏达商');
          if(!belongs(selected(),'宏达科技','商务') || create())return false;
          return ['宏达商务','宏达科技商务','宏达 商务'].every(v=>{
            find(v);return only('宏达科技','商务');
          });
        """)
        self.check("ambiguous initials offer both paths with Hongda first", """
          return ['hdsw','hd sw'].every(v=>{
            find(v);
            return !create() && belongs(selected(),'宏达科技','商务') &&
              rows().some(n=>belongs(n,'恒大电子','商务'));
          });
        """)
        self.check("same subcategory stays distinguishable across customers", """
          find('商务');
          if(!['宏达科技','恒大电子'].every(c=>rows().some(n=>belongs(n,c,'商务'))))return false;
          find('恒大商务');if(!only('恒大电子','商务'))return false;
          find('宏达门禁');return only('宏达科技','门禁');
        """)
        self.js("$('#query').focus();$('#query').setSelectionRange(4,4)")
        for _ in range(2):
            QTest.keyClick(self.view.focusProxy(), Qt.Key_Backspace)
        QTest.qWait(120)
        self.check("backspace restores selectable parent", """
          return $('#query').value==='宏达' && rows().some(n=>belongs(n,'宏达科技','门禁')) &&
            selected()?.dataset.pick===%s;
        """ % json.dumps(parent))
        self.check("Enter can save to parent directly", """
          key('Enter');tap('#openLog');
          const name=text($('#logList .name'));
          return state(1) && name.includes('宏达科技') && !/商务|门禁|控制器|音箱|门锁/.test(name);
        """)
        self.check("two input method commits and held Enter do not file early", """
          tap('#logClose');capture();
          for(const value of ['宏达','宏达商务']){
            $('#query').dispatchEvent(new CompositionEvent('compositionstart',{bubbles:true}));
            find(value);key('Enter');
            if(!state(1)||!open())return false;
            $('#query').dispatchEvent(new CompositionEvent('compositionend',{bubbles:true}));
          }
          key('Enter',{repeat:true});
          return state(1) && open() && only('宏达科技','商务');
        """)
        self.check("one Enter saves the quote to the exact child", """
          key('Enter');key('Enter',{repeat:true});tap('#openLog');
          const card=$('#logList [data-record]');
          const name=text(card.querySelector('.name'));
          return state(2) && name.includes('宏达科技') && name.includes('商务') &&
            text(card).includes('12V');
        """)
        self.check("unknown suffix creates a child under the known parent", """
          tap('#logClose');capture();find('宏达法务');
          if(!create()||!text($('#create')).includes('法务'))return false;
          key('Enter');key('Enter',{repeat:true});tap('#openLog');
          const name=text($('#logList .name'));
          return state(3,51) && name.includes('宏达科技') && name.includes('法务');
        """)
        self.check("new child is discoverable from parent and combined query", """
          tap('#logClose');capture();find('宏达');
          if(!rows().some(n=>belongs(n,'宏达科技','法务')))return false;
          find('宏达法务');return only('宏达科技','法务');
        """)
        self.check("undo child creation leaves siblings and parent intact", """
          key('Escape');tap('#openLog');tap('#logUndo');tap('#logClose');capture();
          find('宏达法务');if(!state(2)||!create())return false;
          find('宏达');if(selected()?.dataset.pick!==%s)return false;
          find('宏达商务');return only('宏达科技','商务');
        """ % json.dumps(parent))
        self.js("tap('#reset');tap('#doReset')")
        QTest.qWait(150)

    def completion(self):
        def press(key):
            QTest.keyClick(self.view.focusProxy(),key)
            QTest.qWait(110)

        self.check("romanized, mixed script and initials", """
          return ['hongdashangwu','HONGDASW','宏达sw','hongda商','HDKJsw','宏达shangw']
            .every(q=>{find(q);return only('宏达科技','商务') && !$('#results .suggestion')});
        """)
        self.check("homophones, fuzzy pronunciation, transposition keep literal spelling", """
          return ['宏达商物','红达商务','宏大商务','hongdasangwu','hongdashanwu','hongdahsangwu']
            .every(q=>{find(q);return only('宏达科技','商务') && visible($('#results .suggestion')) &&
              visible($('#newInstead')) && $('#query').value===q && state(0)});
        """)
        self.check("no short arbitrary typo becomes a fuzzy result", """
          find('宏达法务');return create() && !rows().length && text($('#create')).includes('宏达科技');
        """)
        self.check("IME composition owns Tab and Enter", """
          find('宏达');
          $('#query').dispatchEvent(new CompositionEvent('compositionstart',{bubbles:true}));
          key('Tab');key('Enter');
          $('#query').dispatchEvent(new CompositionEvent('compositionend',{bubbles:true}));
          key('Tab',{isComposing:true});key('Tab',{keyCode:229});
          return state(0) && !visible($('#scope')) && $('#query').value==='宏达';
        """)
        press(Qt.Key_Tab)
        self.check("Tab scopes search without collecting", """
          return visible($('#scope')) && text($('#scope'))==='宏达科技' &&
            !$('#query').value && rows().length>1 && rows().every(n=>belongs(n,'宏达科技')) &&
            document.activeElement===$('#query') && state(0);
        """)
        press(Qt.Key_Backspace)
        self.check("empty backspace exits scope", "return !visible($('#scope')) && state(0)")
        self.js("find('hdsw')")
        press(Qt.Key_Down)
        press(Qt.Key_Tab)
        self.check("Tab respects the selected ambiguous destination", """
          return text($('#scope'))==='恒大电子' && $('#query').value==='商务' &&
            only('恒大电子','商务') && state(0);
        """)
        press(Qt.Key_Escape)
        self.js("capture();find('宏达商物')")
        press(Qt.Key_Tab)
        self.check("Tab accepts spelling suggestion and keeps quote pending", """
          return text($('#scope'))==='宏达科技' && $('#query').value==='商务' &&
            !$('#newInstead') && only('宏达科技','商务') && state(0) &&
            text($('#results .accepted')).includes('已采纳') && text($('#hint'))==='确认收下';
        """)
        press(Qt.Key_Return)
        self.check("Enter actually commits the corrected destination", """
          tap('#openLog');
          return state(1) && text($('#logList .name')).includes('商务');
        """)
        self.js("tap('#logClose');capture();find('宏达商物')")
        self.check("fuzzy suggestion is for Tab, not the direct Enter destination", """
          return text(selected()).includes('Tab') && text($('#newInstead')).includes('商物') &&
            text($('#newInstead')).includes('新建') && !$('#newInstead').closest('[role=listbox]') &&
            $('#query').value==='宏达商物' && state(1);
        """)
        press(Qt.Key_Return)
        self.check("literal new sibling is preferred on its next exact search", """
          tap('#openLog');
          const path=text($('#logList .name'));tap('#logClose');capture();find('宏达商物');
          return state(2,51) && path.includes('宏达科技') && path.includes('商物') &&
            only('宏达科技','商物') && !$('#newInstead') && !$('#results .suggestion');
        """)
        self.check("undo restores the suggestion, not an orphaned path", """
          key('Escape');tap('#openLog');tap('#logUndo');tap('#logClose');capture();find('宏达商物');
          return state(1) && only('宏达科技','商务') && visible($('#newInstead'));
        """)
        self.check("scoped creation attaches only to the chosen client", """
          find('恒大');key('Tab');find('法务');key('Enter');capture();find('法务');
          return state(2,51) && only('恒大电子','法务');
        """)
        self.check("new subcategory supports full pinyin and combined initials", """
          return ['hengdafawu','hdfw','恒大fw'].every(q=>{find(q);return only('恒大电子','法务')});
        """)
        self.js("tap('#reset');tap('#doReset')")
        QTest.qWait(140)

    def suggestion_actions(self):
        def press(k):
            QTest.keyClick(self.view.focusProxy(),k)
            QTest.qWait(90)

        def reset():
            self.js("if ($('#log').open)tap('#logClose');tap('#reset');tap('#doReset')")
            QTest.qWait(110)

        self.check("moving between homophones changes only the Tab target", """
          find('商物');
          const raw=text($('#newInstead')), first=selected();
          key('ArrowDown');
          return rows().length>=2 && selected()!==first && text($('#newInstead'))===raw &&
            $('#query').value==='商物' && !visible($('#scope')) && state(0);
        """)
        press(Qt.Key_Return)
        self.check("Enter after arrows keeps the original spelling at the root", """
          tap('#openLog');
          return state(1,51) && text($('#logList .name'))==='商物';
        """)
        reset()
        self.js("find('商物')")
        press(Qt.Key_Down)
        wanted=self.js("return pathOf(selected()).split(' · ')[0]")
        press(Qt.Key_Tab)
        self.check("Tab accepts only the highlighted client, no save", """
          return state(0) && open() && !visible($('#newInstead')) &&
            pathOf(selected()).split(' · ')[0]===%s && $('#query').value==='商务';
        """ % json.dumps(wanted))
        press(Qt.Key_Return)
        self.check("Enter after Tab saves the highlighted client's exact path", """
          tap('#openLog');return state(1) && $('#logList .name').textContent===%s;
        """ % json.dumps(wanted))
        reset()
        self.check("only explicitly accepted fuzzy parent becomes the current scope", """
          find('红达');key('Tab');
          if(!state(0)||text($('#scope'))!=='宏达科技'||!open())return false;
          key('Enter');tap('#openLog');
          return state(1) && text($('#logList .name'))==='宏达科技';
        """)
        reset()
        self.check("IME and key repeats leave both actions pending", """
          find('宏达商物');
          for(const opts of [{isComposing:true},{keyCode:229},{repeat:true}]){
            key('Tab',opts);key('Enter',opts);
          }
          $('#query').dispatchEvent(new CompositionEvent('compositionstart',{bubbles:true}));
          key('Tab');key('Enter');
          $('#query').dispatchEvent(new CompositionEvent('compositionend',{bubbles:true}));
          return open() && state(0) && $('#query').value==='宏达商物' && visible($('#newInstead'));
        """)
        self.tap('#results [data-pick]')
        self.check("mouse suggestion click accepts only, Escape cancels", """
          const ok=open() && state(0) && $('#query').value==='商务' && !visible($('#newInstead'));
          key('Escape');return ok && !open() && state(0);
        """)
        self.js("capture();find('宏达商物')")
        self.tap('#newInstead')
        self.check("click on the literal row creates the displayed path", """
          if(!state(1,51) || open())return false;
          tap('#openLog');return $('#logList .name').textContent==='宏达科技 / 商物';
        """)
        reset()
        self.check("editing after Tab routes by the latest uncorrected input", """
          find('宏达商物');key('Tab');find('商雾');key('Enter');
          tap('#openLog');return state(1,51) && $('#logList .name').textContent==='宏达科技 / 商雾';
        """)
        reset()
        self.check("romanized fuzzy input preserves spelling under a locked parent", """
          find('宏达');key('Tab');find('HongDaSangWu');
          if(!visible($('#newInstead'))||!text($('#newInstead')).includes('HongDaSangWu'))return false;
          key('Enter');tap('#openLog');
          if(!state(1,51)||$('#logList .name').textContent!=='宏达科技 / HongDaSangWu')return false;
          tap('#logClose');capture();find('宏达');key('Tab');find('HongDaSangWu');
          key('Enter');return state(2,51);
        """)
        reset()
        self.check("changing a record through fuzzy Enter and undo preserves the source", """
          find('018');key('Enter');tap('#openLog');tap('.history-actions button');
          find('宏达商物');
          if (!text($('#newInstead')).includes('新建并移入'))return false;
          key('Enter');
          if(!state(1,51)||!text($('#logList .name')).includes('商物'))return false;
          tap('#logUndo');
          return state(1) && text($('#logList .name')).includes('智能控制器') &&
            text($('#logList')).includes('12V');
        """)
        reset()
        self.check("exact matches and ordinary initials keep fast Enter", """
          for (const value of ['宏达商务','宏达商','hdsw','hongdashangwu','宏达sw','009']) {
            if(!open())capture();find(value);
            if($('#results .suggestion')||!belongs(selected(),'宏达科技','商务'))return false;
            key('Enter');
          }
          tap('#openLog');
          return state(6) && all('#logList .name').every(n=>n.textContent==='宏达科技 / 商务');
        """)
        reset()

    def scoped_paths(self):
        self.check("enter after scoping stays at parent", """
          find('宏达');key('Tab');
          if(!selected() || text(selected()).includes('控制器'))return false;
          key('Enter');tap('#openLog');
          return text($('#logList .name'))==='宏达科技' && state(1);
        """)
        self.check("full paths entered after Tab do not make duplicate children", """
          tap('#logClose');capture();find('宏达');key('Tab');
          return ['宏达商务','宏达科技商务','宏达商物','hdsw','hongdashangwu'].every(v=>{
            find(v);return only('宏达科技','商务');
          });
        """)
        self.check("different customer never silently changes scope or creates", """
          find('恒大商务');key('Enter');
          return visible($('.switchClient')) && !rows().length && !create() && state(1) && open();
        """)
        self.check("explicit Tab permits changing a conflicting customer", """
          key('Tab');return state(1) && !visible($('#scope')) && only('恒大电子','商务');
        """)
        self.check("explicit third level and short customer plus leaf lookup", """
          find('宏达商务 合同');key('Enter');capture();
          return state(2,51) && ['宏达商务合同','宏达合同','宏达 合同'].every(v=>{
            find(v);return only('宏达科技','合同') && belongs(selected(),'商务');
          });
        """)
        self.check("Tab still confirms the exact intermediate branch before its child", """
          find('宏达商务');key('Tab');key('Enter');tap('#openLog');
          const path=text($('#logList .name'));
          return state(3,51) && path.includes('商务') && !path.includes('合同');
        """)
        self.check("no match Tab leaves creation pending", """
          tap('#logClose');capture();find('新分类不应提前保存');key('Tab');
          return state(3,51) && create() && open() && document.activeElement===$('#query');
        """)
        self.js("tap('#reset');tap('#doReset')")
        QTest.qWait(120)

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
              for (const value of ['', 'hd', '宏达商物', '红达', 'hongdasangwu', '新建测试分类'.repeat(6)]) {
                find(value);
                const panel=$('#picker'), box=panel.getBoundingClientRect();
                if ($('#results .suggestion')) {
                  const action=$('#newInstead').getBoundingClientRect();
                  if (action.left<box.left || action.right>box.right+1 || action.bottom>box.bottom+1 ||
                    action.bottom>innerHeight+1 || action.top < $('#results').getBoundingClientRect().bottom-1) return false;
                }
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
            probe.hierarchy()
            probe.completion()
            probe.suggestion_actions()
            probe.scoped_paths()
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
