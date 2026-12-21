"""End-to-end synthetic manager, docking, and rapid-import paths."""
from __future__ import annotations
from check import HERE, QTest, QApplication, Qt, QPoint, Stage, Library
from PySide6.QtCore import QEvent,QPointF
from PySide6.QtGui import QMouseEvent
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import os


class Interaction(Library):
    def spot(self, selector):
        return QPoint(*self.js("""
          const n=one(%s); if(!visible(n))throw Error("Invisible "+%s);
          const r=n.getBoundingClientRect();
          return [Math.round(r.x+r.width/2),Math.round(r.y+r.height/2)];
        """%(json.dumps(selector),json.dumps(selector))))

    def point(self, kind, where, alt=False):
        widget=self.stage.view.focusProxy()
        event=QMouseEvent(kind,QPointF(where),QPointF(widget.mapToGlobal(where)),
            Qt.NoButton if kind==QEvent.MouseMove else Qt.LeftButton,
            Qt.NoButton if kind==QEvent.MouseButtonRelease else Qt.LeftButton,
            Qt.AltModifier if alt else Qt.NoModifier)
        QApplication.sendEvent(widget,event)
        QTest.qWait(70)

    def slide(self,start,end,alt=False):
        for j in range(1,6):
            p=QPoint(round(start.x()+(end.x()-start.x())*j/5),round(start.y()+(end.y()-start.y())*j/5))
            self.point(QEvent.MouseMove,p,alt)
        self.point(QEvent.MouseButtonRelease,end,alt)
        QTest.qWait(150)

    def gesture(self,initiator,destination,alt=False):
        start=self.spot(initiator)
        self.point(QEvent.MouseButtonPress,start,alt)
        self.slide(start,self.spot(destination),alt)

    def wheel(self):
        start=self.js("return total")
        self.click('#hideManager')
        self.click('[data-capture-mode=wheel]')
        self.gesture('[data-sample="0"]','[data-spoke="7"]',True)
        self.check('Alt and drag creates one record, no extra importer',
                   f"state.state==='hidden' && !opened && total==={start+1} && text(one('#notice')).includes('宏达科技 / 商务')")
        self.click('#undo')
        self.check('undo from the desktop',f"total==={start} && !opened && !manager")
        self.click('[data-sample="0"]')
        self.check('six targets in wheel', "nodes('[data-spoke]').length===6 && shown('#capHub')")
        self.gesture('#capHub','#capHub')
        self.check('no implicit submit at center',f"opened && total==={start}")
        p=self.spot('#capHub')
        self.point(QEvent.MouseButtonPress,p)
        self.slide(p,QPoint(18,85))
        self.check('outside release does not submit',f"opened && total==={start}")
        self.gesture('#capHub','[data-spoke="2"]')
        self.check('center to destination drag commits once',f"total==={start+1} && !opened && !manager")
        self.click('#launchCapture')
        self.click('#capture [data-mode=columns]')
        self.click('[data-client="38"]')
        self.check("client and multiple subcategories","shown('[data-collect=\"7\"]') && shown('[data-collect=\"6\"]')")
        self.click('#capture [data-purpose="收藏"]')
        self.click('[data-collect="7"]')
        self.check('columns click commits to the selected folder',f"!opened && total==={start+2} && !manager")
        self.click('#showManager')
        self.click('[data-nav=stars]')
        self.check('starred entry from columns appears', "volts(items[0]) && text(items[0]).includes('商务')")
        self.click('[data-nav=all]')
        self.click('#launchCapture')
        self.input('#capQuery','hdsw')
        self.check('typing switches column to search', "state.mode==='type' && nodes('#capture [data-pick]').length===2")
        self.key(Qt.Key_Down)
        saved=self.js("return one('#capture [data-pick][aria-selected=true]').dataset.pick")
        self.click('#capture [data-mode=wheel]')
        self.click('#capture [data-mode=type]')
        self.check('switching back retains both query and active client',
                   "query.value==='hdsw' && one('#capture [data-pick][aria-selected=true]').dataset.pick==="+json.dumps(saved))
        self.key(Qt.Key_Escape)
        self.click('#pinChoices')
        self.js("""one('#slot-0').value='6';one('#slot-0').dispatchEvent(new Event('change'))""")
        self.click('#savePins')
        self.click('#launchCapture')
        self.click('#capture [data-mode=wheel]')
        self.check('pin replacement preserves six unique destinations',"""
          nodes('[data-spoke]')[0].dataset.spoke==='6' && new Set(nodes('[data-spoke]').map(n=>n.dataset.spoke)).size===6
        """)
        self.click('#capCancel')

    def manager_actions(self):
        self.click('[data-nav=all]')
        self.click('#items [data-item="17"]')
        self.js("""one('[data-item="1"]').dispatchEvent(new MouseEvent('click',{bubbles:true,ctrlKey:true}))""")
        self.check("ctrl multi selection","nodes('#items [aria-selected=true]').length===2")
        self.click('[data-item="1"] .rowMore')
        self.js("""nodes('#popupMenu button').find(b=>text(b).includes('加入待办')).click()""")
        self.check('marking batches preserves completed rows',"""
          one('[data-item="17"]').classList.contains('complete') && shown('[data-item="1"] .taskMark')
        """)
        self.click('#undo')
        self.check('undo task batching preserves previous flags',"""
          one('[data-item="17"]').classList.contains('complete') && !shown('[data-item="1"] .taskMark')
        """)
        self.js("""
          const dt=new DataTransfer(), from=one('#items [data-item="1"]'),to=one('#tree [data-project="7"]');
          for(const [n,k] of [[from,'dragstart'],[to,'dragover'],[to,'drop'],[from,'dragend']])
            n.dispatchEvent(new DragEvent(k,{bubbles:true,cancelable:true,dataTransfer:dt}));
        """)
        self.check('two entries move via internal drop', """
          ['1','17'].every(id=>text(one('[data-item="'+id+'"]')).includes('商务'))
        """)
        self.click('#undo')
        self.check('undo restores two original folders', """
          text(one('[data-item="1"]')).includes('智能控制器') && text(one('[data-item="17"]')).includes('门禁')
        """)
        self.click('#items [data-item="1"]')
        self.click('#preview .previewActions .pill')
        self.input('.dialogSearch','青禾照明')
        self.key(Qt.Key_Return)
        self.check('move by typed destination', "text(one('[data-item=\"1\"]')).includes('青禾')")
        self.click('#undo')
        self.click('#items [data-item="1"] .rowMore')
        self.click('#popupMenu .danger')
        self.click('[data-nav=trash]')
        self.check('recycle item',"""items.length===1 && items[0].dataset.item==='1'""")
        self.click('#preview .previewActions button')
        self.check("restore from recycle bin","!items.length")
        self.click('[data-nav=all]')
        self.click('#items [data-item="1"]')
        self.click('#preview .previewActions button:nth-child(2)')
        self.input('#editNote','演示备注：调试后核对设置')
        self.click('#launchCapture')
        self.check('can open import while editing',"opened && shown('#editNote')")
        self.click('#capUnsorted')
        self.check('in-progress edit survives capture',"""!opened && shown('#editNote') && one('#editNote').value.includes('演示备注')""")
        self.click('#formSheet .primary')
        self.input('#librarySearch','调试后核对')
        self.check('search inside saved notes',"items.length===1 && items[0].dataset.item==='1'")
        self.click('#clearSearch')
        self.click('#tree [data-project="7"]')
        self.click('#newFolder')
        self.input('#folderTitle','合同清单')
        self.click('#formSheet .primary')
        self.check('create child on current path', "text(one('#breadcrumb')).includes('宏达') && text(one('#breadcrumb')).includes('合同清单')")
        self.click('#back')
        self.check('back restores parent', "one('#viewTitle').textContent==='商务'")
        self.click('#forward')
        self.check('forward restores child', "one('#viewTitle').textContent==='合同清单'")
        self.click('[data-nav=all]')

    def mixed_sources(self):
        self.click('#hideManager')
        self.click('[data-capture-mode=type]')
        base=self.js('return total')
        self.js("""
          const s=getSelection(),n=one('[data-sample="0"] .sampleText').firstChild;
          const i=n.data.indexOf('12V');
          s.removeAllRanges();
          s.setBaseAndExtent(n,i,n,i+3);
        """)
        self.alt_sample()
        self.check('only the selected fragment is offered', """
          opened && one('#capText').textContent==='12V' && text(one('#capFrom')).includes('宏达')
        """)
        self.key(Qt.Key_Escape)
        self.js("""getSelection().removeAllRanges();one('[data-sample="5"] .sampleOpen').focus()""")
        self.key(Qt.Key_Return)
        self.check('keyboard activation opens mail without committing it', f"""
          opened && total==={base} && text(one('#capFrom')).includes('样板寄送安排') &&
          text(one('#capText')).includes('测试报告')
        """)
        self.key(Qt.Key_Escape)
        self.check('cancel puts keyboard focus back in the stream', """
          document.activeElement===one('[data-sample="5"] .sampleOpen')
        """)
        for sample, name in ((7,'12V 电源原理图.pdf'),(10,'灯具实测.png'),(8,'报价单.xlsx')):
            row=f'[data-sample="{sample}"]'
            self.js("one(%s).scrollIntoView({block:'nearest'})" % json.dumps(row))
            QTest.qWait(70)
            QTest.mouseClick(self.stage.view.focusProxy(),Qt.LeftButton,Qt.NoModifier,self.spot(row+' .sampleOpen'))
            self.check('file preview links the original '+name, f"""
              opened && text(one('#capFrom')).includes('仅关联原件') &&
              one('#capText').textContent==={json.dumps(name)}
            """)
            self.key(Qt.Key_Escape)
        self.stage.ready(390,780)
        self.click('#toggleDraft')
        self.js("""
            const d=one('#draft');d.focus();d.setSelectionRange(0,6);d.dispatchEvent(new Event('select'))
        """)
        self.click('#grabText')
        self.check('narrow document selection still imports', """
          opened && one('#capText').textContent===one('#draft').value.slice(0,6)
        """)
        self.key(Qt.Key_Escape)
        self.click('#toggleDraft')
        self.js("one('#samples').scrollTop=0")
        self.click('[data-sample="5"] .sampleOpen')
        self.key(Qt.Key_Escape)
        self.check('closing mail leaves a deliberately collapsed document alone',
                   f"total==={base} && shown('#samples') && !shown('#draft') && !opened")
        self.stage.ready(1440,900)
        self.click('#showManager')

    def batch_and_draft(self):
        base=self.js('return total')
        self.click('#hideManager')
        self.click('[data-capture-mode=type]')
        self.check('one chronological stream without any source switcher',"""
          (()=>{const rows=nodes('#samples [data-sample]');
           const stamps=rows.map(el=>el.querySelector('time').textContent);
           return !one('#sourceTabs,#sourceApp [data-scene],#sourceApp [role=tab]') &&
             rows.length===11 && rows.every((r,i)=>!i||stamps[i-1]>stamps[i]) &&
             ['.t-chat','.t-mail','.t-pdf'].every(kind=>rows.slice(0,3).some(r=>r.querySelector(kind)));
          })()
        """)
        self.click('[data-sample="0"] .sampleAdd')
        self.click('[data-sample="2"] .sampleAdd')
        self.click('[data-sample="4"] .sampleAdd')
        self.click('[data-sample="8"] .sampleAdd')
        self.check('batches stay separate',"""
          nodes('#sourceFoot button').length===2 && text(one('#sourceFoot button')).includes('3 项')
        """)
        self.click('#sourceFoot button')
        self.input('#capQuery','宏达商务')
        self.key(Qt.Key_Return)
        self.check('one customer only',f"""
          total==={base+3} && !opened && !manager && nodes('#sourceFoot button').length===1 &&
          text(one('#sourceFoot button')).includes('青禾')
        """)
        self.click('#undo')
        self.check('undo whole batch',f"total==={base}")
        self.js(r"""
          const d=one('#draft');d.focus();d.value='青禾方案样板\n'.repeat(70);d.setSelectionRange(197,204);
          d.scrollTop=350;d.dispatchEvent(new Event('scroll'));
          window._before=[d.value,d.selectionStart,d.selectionEnd,d.scrollTop];
        """)
        self.alt_sample()
        self.input('#capQuery','宏达商务')
        self.key(Qt.Key_Return)
        self.check('source draft restored after collecting for someone else',"""
          (()=>{const d=one('#draft'),v=window._before;return !manager&&!opened && d===document.activeElement &&
            d.value===v[0] && d.selectionStart===v[1] && d.selectionEnd===v[2] && Math.abs(d.scrollTop-v[3])<2;})()
        """)
        self.click('#showManager')

    def hover(self,where):
        target=self.stage.view.focusProxy()
        event=QMouseEvent(QEvent.MouseMove,QPointF(where),QPointF(target.mapToGlobal(where)),
                          Qt.NoButton,Qt.NoButton,Qt.NoModifier)
        QApplication.sendEvent(target,event)
        QTest.qWait(100)

    def paused_transition(self):
        # Simulate a renderer that receives no animation completion ticks.
        self.js("""
            const win=one('#manager');
            const normal=win.animate.bind(win);
            win.animate=(...args)=>{const a=normal(...args);a.pause();return a;};
        """)
        self.click('#dockManager')
        self.check('docking settles even when frames pause',"state.state==='edge' && shown('#edgeTab')")
        self.click('#showManager')
        self.click('#dockManager')
        self.click('#showManager')
        QTest.qWait(360)
        self.check('cancelled transition cannot hide reopened manager',"state.state==='shown' && manager")
        self.js("delete one('#manager').animate")

    def dock(self):
        grip=self.spot('#titlebar .grow')
        self.point(QEvent.MouseButtonPress,grip)
        self.slide(grip,grip+QPoint(85,0))
        self.check('frame edge docks without dragging cursor to the edge',"""
          state.edge==='right' && Math.abs(one('#manager').getBoundingClientRect().right-innerWidth)<2
        """)
        self.hover(QPoint(14,310))
        self.check('auto hide when the pointer leaves',"""state.state==='edge'&&!manager&&shown('#edgeTab')""")
        self.hover(self.spot('#edgeTab'))
        self.check('hover reopens window',"manager && state.state==='shown'")
        self.click('#pinManager')
        self.hover(QPoint(14,310))
        QTest.qWait(840)
        self.check('pin suspends auto-hide',"manager && one('#pinManager').getAttribute('aria-pressed')==='true'")
        self.click('#pinManager')
        grip=self.spot('#titlebar .grow')
        self.point(QEvent.MouseButtonPress,grip)
        self.slide(grip,grip-QPoint(50,0))
        self.check('drag into workspace releases the edge',"manager && state.edge===''")
        corner=self.spot('#resizeCorner')
        old=self.js("return one('#manager').clientWidth")
        self.point(QEvent.MouseButtonPress,corner)
        self.slide(corner,corner-QPoint(140,60))
        self.check('resize is independent from capture',f"manager && !opened && one('#manager').clientWidth<{old-100}")
        self.click('#maxManager')
        self.check('maximized',"Math.abs(one('#manager').offsetWidth-innerWidth)<2")
        self.click('#maxManager')
        self.check('restore user size',f"one('#manager').clientWidth<{old-100}")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('html',nargs='?',type=Path,default=HERE/'index.html')
    args=parser.parse_args()
    with TemporaryDirectory(prefix='Shanji-Window-') as folder:
        os.environ.update(LOCALAPPDATA=folder,APPDATA=folder,TEMP=folder,TMP=folder)
        app=QApplication([])
        stage=Stage(args.html,1440,900,offscreen=True)
        try:
            demo=Interaction(stage)
            demo.wheel()
            demo.manager_actions()
            demo.mixed_sources()
            demo.batch_and_draft()
            demo.dock()
            demo.paused_transition()
            stage.assert_clean()
            print(demo.passed,'interaction checks passed')
        finally:
            stage.close()
            app.processEvents()


if __name__=='__main__':
    main()
