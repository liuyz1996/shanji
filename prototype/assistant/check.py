"""Check two offline pages using only the dedicated test window and fictional data."""
import json
import os
import tempfile
from pathlib import Path

from PySide6.QtCore import QUrl, Qt
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWebEngineCore import QWebEngineProfile, QWebEnginePage
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication

root = Path(__file__).resolve().parents[1]
folder = tempfile.TemporaryDirectory()
os.environ["LOCALAPPDATA"] = folder.name
app = QApplication([])
view = QWebEngineView()
profile = QWebEngineProfile(view)
view.setPage(QWebEnginePage(profile, view))
view.setWindowFlag(Qt.WindowTransparentForInput, True)
view.setAttribute(Qt.WA_ShowWithoutActivating)
view.setWindowOpacity(0)
view.resize(1280, 816)
view.show()
checks = []


def open_demo(name):
    spy = QSignalSpy(view.loadFinished)
    view.load(QUrl.fromLocalFile(str(root / name / "index.html")))
    assert spy.wait(15000) and spy.at(0)[0]
    QTest.qWait(340)


def step(code):
    helper = """const click=s=>document.querySelector(s).click(),
      key=k=>new KeyboardEvent('keydown',{key:k,bubbles:true,cancelable:true});"""
    result = []
    expression = "JSON.stringify((()=>{" + helper + "try{" + code + "}catch(e){return String(e)}})())"
    view.page().runJavaScript(expression, 0, result.append)
    for _ in range(200):
        if result:
            break
        QTest.qWait(15)
    assert result and result[0] and json.loads(result[0]) is True, (code, result)
    checks.append(True)


def sizes(name):
    for width in (360, 390, 768, 930, 1280):
        view.resize(width, 816)
        QTest.qWait(110)
        step("return document.documentElement.scrollWidth<=innerWidth")
    print(name, "widths OK")


open_demo("assistant")
sizes('assistant')
step("click('#invoke');return $('picker').open && $('choices').children.length===3")
step("click('#cancel');return !doc().notes.length")
step("click('#mail');click('#invoke');click('#choices button:nth-child(2)');click('#apply');return doc().notes.length===1 && doc().text.includes('温升')")
step("click('#undo');return !doc().notes.length && !doc().text.includes('温升')")
step("click('#projects button:nth-child(2)');click('#chat');click('#plugin');click('#invoke');return $('choices').children.length===2 && !actions.includes('引用')")
step("click('#apply');return doc().notes.length===1 && docs[0].notes.length===0")
step("click('#unread');const locked=$('apply').disabled;$('manual').value='模拟';$('manual').oninput();$('dest').value='2';$('dest').onchange();click('#apply');return locked && docs[2].notes.length===1 && doc().notes.length===1")
step("let n=elNode();function elNode(){return $('turns').querySelector('p')};let r=document.createRange();r.setStart(n.firstChild,0);r.setEnd(n.firstChild,2);const s=getSelection();s.removeAllRanges();s.addRange(r);n.click();click('#invoke');return $('quote').textContent==='门店'")
step("click('#cancel');return true")
open_demo("addins")
sizes('excel')
step("return document.querySelectorAll('.range').length===6 && !totals.E")
step("click('#discard');return !document.querySelectorAll('.range').length && !totals.E")
step("$('formula').value='sum';$('formula').oninput();$('formula').dispatchEvent(key('ArrowDown'));$('formula').dispatchEvent(key('Tab'));return totals.E==='C'&&$('saveE').textContent==='15 件'")
step("click('#undo');return !totals.E")
step("$('formula').value='=MAX('; $('formula').oninput();return !ready() && $('approve').disabled")
step("click('#saveC');$('formula').value='=sum('; $('formula').oninput();$('formula').dispatchEvent(key('Enter'));return totals.C==='C'")
step("let n=document.querySelector('td input');n.value=3;n.dispatchEvent(new Event('input',{bubbles:true}));return $('saveC').textContent==='16 件'")
step("click('#tabP');return $('canvas').querySelector('svg')!==null && !pages[0].kind")
sizes('ppt')
step("$('heading').value='纹波测试';$('heading').dispatchEvent(new Event('input'));return pick===1 && overlay")
step("$('heading').value='无匹配';$('heading').dispatchEvent(new Event('input'));return !overlay")
step("$('heading').value='12V电源';$('heading').dispatchEvent(new Event('input'));return pick===0 && overlay")
step("click('#approve');return pages[0].kind===0&&!overlay")
step("click('#options button:last-child');return pages.length===1&&!!document.querySelector('.history-preview')")
step("click('#approve');return pages.length===2&&slide===1")
step("click('#undo');return pages.length===1&&pages[0].kind===0")
step("$('host').selectedIndex=2;$('host').onchange();click('#options button');return $('approve').disabled")
step("click('#tabX');$('formula').value='SUM';$('formula').oninput();click('#approve');return $('approve').disabled && !totals.E")
view.close()
print(f"{len(checks)} checks passed")
