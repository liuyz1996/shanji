"""Verify that every inline prototype actually opens and survives stage switches."""
import json
from pathlib import Path
import sys

from PySide6.QtCore import Qt, QUrl
from PySide6.QtWidgets import QApplication
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtTest import QTest, QSignalSpy

from prototype_hub import ROOT, INPUTS, build


def main():
    path = ROOT / "prototype/stages.html"
    assert build()==path.read_text(encoding="utf8")
    app = QApplication([])
    view = QWebEngineView()
    profile = QWebEngineProfile(view)
    page = QWebEnginePage(profile, view)
    view.setPage(page)
    view.setWindowFlag(Qt.WindowTransparentForInput,True)
    view.setAttribute(Qt.WA_ShowWithoutActivating)
    view.setWindowOpacity(0)
    view.resize(1280,850)
    loaded = QSignalSpy(view.loadFinished)
    view.show()
    view.load(QUrl.fromLocalFile(str(path)))
    assert loaded.wait(15000) and loaded.at(0)[0]

    def js(code):
        done=[]
        page.runJavaScript("JSON.stringify((()=>{"+code+"})())",0,done.append)
        for _ in range(120):
            if done:
                return json.loads(done[0]) if done[0] else None
            QTest.qWait(20)
        raise TimeoutError("No renderer reply")

    for width in (1280, 390):
        view.resize(width,850)
        QTest.qWait(200)
        for i, (key, label, _, _) in enumerate(INPUTS):
            js(f"document.querySelectorAll('#nav a')[{i}].click()")
            QTest.qWait(300)
            info = js("""
              const frame=document.querySelector('iframe:not([hidden])');
              const d=frame.contentDocument;
              return [location.hash,frame.title,d.title,d.querySelectorAll('button').length,
                      document.documentElement.scrollWidth,d.documentElement.scrollWidth,frame.clientWidth];
            """)
            print(key,width,info)
            assert info[0]=='#'+key and info[1]==label and info[2] and info[3]>=2
            assert info[4]<=width and info[5]<=info[6]+1
            assert js("document.querySelector('#tips').click();return !!document.querySelector('dialog[open]')")
            js("document.querySelector('dialog').close()")
            if width==1280 and len(sys.argv)>1:
                QTest.qWait(140)
                assert view.grab().save(str(Path(sys.argv[1]) / (key+'-wide.png')))
    assert js("return document.querySelectorAll('iframe').length===5")
    view.close()
    app.processEvents()


if __name__ == '__main__':
    main()
