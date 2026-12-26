"""Exercise the six comparison states and gallery in the standalone handoff."""
from pathlib import Path
import sys
from PySide6.QtCore import QUrl
from PySide6.QtTest import QSignalSpy,QTest
from PySide6.QtWidgets import QApplication
from tools.check_docs import Reader

app=QApplication([])
reader=Reader()
try:
    for url in sys.argv[1:]:
        spy=QSignalSpy(reader.view.loadFinished)
        reader.view.load(QUrl.fromLocalFile(str(Path(url).resolve())))
        assert spy.wait(20000) and spy.at(0)[0]
        QTest.qWait(340)
        def js(s):
            r=[]
            reader.view.page().runJavaScript('(()=>{'+s+'})()',0,r.append)
            for i in range(300):
                QTest.qWait(10)
                if r:return r[0]
            raise TimeoutError(s)
        assert js('return document.querySelectorAll("#pages button").length')==6
        for width in (360,768,1440):
            reader.view.resize(width,850);QTest.qWait(130)
            for index in range(6):
                js(f'document.querySelectorAll("#pages button")[{index}].click()')
                QTest.qWait(100)
                assert js("return Array.from(document.images).filter(i=>!i.closest('dialog')).every(i=>i.complete&&i.naturalWidth>0)") is True
                assert js("return document.documentElement.scrollWidth<=innerWidth+1"),(width,index)
                js("document.querySelector('#over').click();document.querySelector('#divide').value=34;document.querySelector('#divide').dispatchEvent(new Event('input'))")
                assert js("return !document.querySelector('#stack').hidden && document.querySelector('#sheet').style.getPropertyValue('--cut')==='34%'")
                js("document.querySelector('#side').click()")
        assert js("document.querySelector('#more button').click();return document.querySelector('#zoom').open")
        QTest.qWait(140)
        assert js("return document.querySelector('#focused').naturalWidth>0")
        js("document.querySelector('#dismiss').click()")
        print(Path(url).name, '6 scene pairs, slider, gallery, widths 360/768/1440 OK')
finally:
    reader.view.close()
    app.processEvents()
