"""03.1 slider with in-process pointer events, isolated settings and real host saves."""
from unittest.mock import patch

from PySide6.QtCore import QEvent, QPoint, QPointF, QSettings, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from qa import test_usability as pointer
from qa.surface import SurfaceHarness, Watch
from shanji.desktop.docking import Dock


class Preferences(SurfaceHarness):
    tap = pointer.Usability.tap
    key = pointer.Usability.key

    def setUp(self):
        super().setUp()
        self.actions = []
        self.js("""
          click('#pin');
          window.setAlpha=(v,commit=false)=>{
            const s=el('#transparency');
            s.value=v;s.dispatchEvent(new Event('input',{bubbles:true}));
            if(commit)s.dispatchEvent(new Event('change',{bubbles:true}));
          };
          window.alphaData=()=>{
            const s=el('#transparency');
            return [s.valueAsNumber,s.getAttribute('aria-valuetext'),el('#alphaValue').value,
              parseFloat(getComputedStyle(shelf).getPropertyValue('--panel-alpha')),
              parseFloat(s.parentNode.style.getPropertyValue('--pos'))];
          };
          setAlpha(4,true);
        """)
        self.js("el('#transparency').scrollIntoView({block:'center'})")
        QTest.qWait(140)

    def tearDown(self):
        self.js("window.sliderCheck?.abort();setAlpha(4,true);menu.hidden=true")
        QTest.qWait(90)
        super().tearDown()

    def saved(self):
        settings = QSettings(self.window.dock.settings.fileName(), QSettings.IniFormat)
        return settings.value('transparency', 4, type=int)

    def send(self, phase, x, y):
        target = self.window.view.focusProxy()
        pos = QPoint(x,y)
        button = Qt.NoButton if phase == QEvent.MouseMove else Qt.LeftButton
        buttons = Qt.NoButton if phase == QEvent.MouseButtonRelease else Qt.LeftButton
        event = QMouseEvent(phase, QPointF(pos), QPointF(target.mapToGlobal(pos)), button, buttons, Qt.NoModifier)
        QApplication.sendEvent(target, event)
        QTest.qWait(40)

    def next_slider_event(self):
        # A running WebEngine process can answer runJavaScript before dispatching
        # an earlier Qt pointer move. Check the very next trusted input, including
        # its value at dispatch, so stale and missing values both fail.
        for _ in range(70):
            sample=self.js("return window.sliderSamples.shift() || null")
            if sample is not None:
                return sample
            QTest.qWait(15)
        self.fail("No native input/change event reached the slider")

    def test_slider_preview_drag_keyboard_then_reset(self):
        x,y,width,height,thumb,track = self.js("""
          const s=el('#transparency'),b=s.getBoundingClientRect();
          window.sliderCheck?.abort();
          window.sliderCheck=new AbortController();
          window.sliderSamples=[];
          for (const kind of ['input','change']) {
            s.addEventListener(kind,e=>{
              if(e.isTrusted)window.sliderSamples.push([kind,...alphaData()]);
            },{signal:sliderCheck.signal});
          }
          return [Math.round(b.x),Math.round(b.y+b.height/2),Math.round(b.width),
            b.height,el('.alphaRail .thumb').offsetWidth,el('.alphaRail .track').offsetHeight]
        """)
        self.assertEqual((height,thumb,track),(30,18,5))
        dock = self.window.dock
        watch=Watch()
        self.window.installEventFilter(watch)
        self.addCleanup(self.window.removeEventFilter,watch)
        self.assertEqual(self.js("return alphaData()"), [4,'4%','4%',0.96,5])
        with patch.object(dock,'save',wraps=dock.save) as save:
            self.send(QEvent.MouseButtonPress, x+9+round((width-18)*.05), y)
            for value in [0,15,80,49]:
                pos=x+9+round((width-18)*value/80)
                self.send(QEvent.MouseMove,pos,y)
                expected=[value,str(value)+'%',str(value)+'%',(100-value)/100,value*100/80]
                self.assertEqual(self.next_slider_event(),['input',*expected])
                self.assertEqual(self.js("return alphaData()"),expected)
                self.assertEqual(self.saved(),4)
            save.assert_not_called()
            self.send(QEvent.MouseButtonRelease,pos,y)
            self.assertEqual(self.next_slider_event(),['change',49,'49%','49%',0.51,61.25])
            self.assertEqual(self.saved(),49)
            self.key(Qt.Key_Right)
            for event in ['input','change']:
                self.assertEqual(self.next_slider_event(),[event,50,'50%','50%',0.5,62.5])
            self.assertEqual(self.js("return alphaData()"), [50,'50%','50%',0.5,62.5])
            self.assertEqual(self.saved(),50)
            self.tap('#resetTransparency')
            QTest.qWait(430)
            self.assertEqual(self.saved(),4)
            self.assertEqual(self.js("return alphaData()"), [4,'4%','4%',0.96,5])
            self.assertEqual(save.call_count,3)
        self.assertEqual(watch.changes,[])

    def test_reset_replaced_by_drag_close_and_repeat(self):
        dock = self.window.dock
        self.js("setAlpha(80,true)")
        self.assertEqual(self.saved(),80)
        with patch.object(dock,'save',wraps=dock.save) as save:
            self.js("click('#resetTransparency');setAlpha(27,true)")
            QTest.qWait(400)
            self.assertEqual(self.saved(),27)
            self.assertEqual(save.call_count,1)
            self.js("click('#resetTransparency');click('#resetTransparency');menu.hidden=true")
            QTest.qWait(410)
            self.assertEqual(self.js("return alphaData()"), [4,'4%','4%',0.96,5])
            self.assertEqual(self.saved(),4)
            self.assertEqual(save.call_count,2)
            self.js("click('#pin');setAlpha(34)")
            self.js("menu.hidden=true")
            QTest.qWait(160)
            self.assertEqual(self.js('return alphaData()[0]'),4)
            self.assertEqual(save.call_count,2)

    def test_real_settings_roundtrip_and_unmodified_opacity(self):
        self.js("setAlpha(80,true)")
        self.assertEqual(self.saved(),80)
        self.assertTrue(self.js("""
            return [shelf,el('#pickP'),el('#alphaValue'),el('#panelMenu'),el('#sjCollect')].every(
              n=>getComputedStyle(n).opacity==='1') && el('label[for=transparency]').control===el('#transparency');
        """))
        for value in (80,4):
            if value==4:
                self.js("click('#resetTransparency')")
                QTest.qWait(510)
            other=Dock(self.window, self.store.folder)
            try:
                self.assertEqual(other.transparency,value)
                self.assertEqual(other.pinned,self.window.dock.pinned)
                self.assertEqual(other.pos,self.window.dock.pos)
            finally:
                other.poll.stop()
                other.timer.stop()
                other.tab.hide()
                other.tab.deleteLater()
                other.timer.deleteLater()
                other.poll.deleteLater()
