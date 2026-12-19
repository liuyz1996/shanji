"""Synthetic checks for the standalone writing prototype, never reading the clipboard."""
from pathlib import Path
import argparse
import json

from PySide6.QtCore import QUrl, Qt
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--capture", type=Path, help="New directory for isolated window screenshots")
    args = parser.parse_args()
    app = QApplication([])
    window = QWebEngineView()
    profile = QWebEngineProfile(window)
    window.setPage(QWebEnginePage(profile, window))
    window.setWindowFlag(Qt.WindowTransparentForInput, True)
    window.setAttribute(Qt.WA_ShowWithoutActivating)
    window.setWindowOpacity(0)
    window.resize(1280, 810)
    ready = QSignalSpy(window.loadFinished)
    window.show()
    window.load(QUrl.fromLocalFile(str(Path(__file__).resolve().with_name('index.html'))))
    assert ready.wait(12000) and ready.at(0)[0]

    def js(code):
        results = []
        window.page().runJavaScript('JSON.stringify((()=>{'+code+'})())', 0, results.append)
        for _ in range(300):
            if results:
                return json.loads(results[0]) if results[0] else None
            QTest.qWait(10)
        raise TimeoutError()

    def check(name, code):
        helpers = """
        const $=s=>document.querySelector(s),click=s=>$(s).click();
        const type=(s,v)=>{const n=$(s);n.focus();n.value=v;n.dispatchEvent(new Event('input'))};
        const key=(k,opts={})=>document.activeElement.dispatchEvent(new KeyboardEvent('keydown',
                    {bubbles:true,cancelable:true,key:k,...opts}));
        const raw=()=>{click('[data-mode=md]');const value=$('#markdown').value;
                       click('[data-mode=edit]');return value};
        """
        result = js(helpers + "try{"+code+"}catch(e){return e.message}")
        print(name, result)
        assert result is True

    try:
        if args.capture:
            args.capture.mkdir(parents=True, exist_ok=False)
        for width in [1280, 1024, 900, 768, 390, 360, 320]:
            window.resize(width, 810)
            for _ in range(45):
                if js("return innerWidth") == width:
                    break
                QTest.qWait(35)
            QTest.qWait(150)
            result = js("""
              const g=document.querySelector('#ghost'),b=document.querySelector('#take');
              return [document.documentElement.scrollWidth,innerWidth,g?.clientWidth,
                g?.scrollWidth,b?.getBoundingClientRect().bottom];
            """)
            print(width, result)
            if args.capture and width in [1280, 390]:
                QTest.qWait(750)
                target = args.capture / f'qa-{width}.png'
                assert not target.exists() and window.grab().save(str(target))
            assert result[0] <= result[1] == width and result[2] and result[2] >= result[3]
        window.resize(1280, 810)
        QTest.qWait(180)
        target = window.focusProxy()
        QTest.keyClick(target, Qt.Key_Down)
        QTest.qWait(140)
        check('keyboard cycle', "return $('#ghost').innerText.includes('V1.4')")
        QTest.keyClick(target, Qt.Key_Tab)
        QTest.qWait(120)
        check('legacy confirmation', "return $('#panel').open&&!$('.placed')")
        check('reject', "click('#close');click('#ignore');return !$('#ghost')&&!$('.placed')")
        check('voltage alone', "type('#line3','12V');return !$('#ghost')")
        check('wrong voltage', "type('#line3','112V电源电路如下图所示');return !$('#ghost')")
        check('decimal voltage', "type('#line3','1.12V电源电路如下图所示');return !$('#ghost')")
        check('old version not auto-recommended', "type('#line3','12V电源 V1.4 电路如下图所示');return !$('#ghost')")
        check('different intent', "type('#line3','12V电路的波形如下图所示');return !$('#ghost')")
        check('different project', "type('#line3','青禾门店12V电路如下图所示');return !$('#ghost')")
        check('IME', """
          type('#line3','12V电源电路如下图所示');
          return !!$('#ghost')&&key('Tab',{isComposing:true})&&key('Tab',{keyCode:229})&&!$('.placed');
        """)
        check('source', """
          click('#why');const result=$('#panel').innerText.includes('评审邮件')||
            $('#panel').innerText.includes('V2.3');click('#close');return result;
        """)
        check('automatic acceptance blocked', "return !raw().includes('shanji://')")
        QTest.keyClick(target, Qt.Key_Escape)
        QTest.qWait(120)
        check('keyboard reject', "return !$('#ghost') && !$('.placed')")
        check('resumed suggestion', "click('#example');return !!$('#ghost')")
        QTest.keyClick(target, Qt.Key_Tab)
        QTest.qWait(120)
        check('accept and inspect', """
          return !!$('.placed')&&!$('#ghost')&&raw().includes('shanji://bc/figure-0');
        """)
        check('undo and redo', """
          click('#undo');const before=!!$('#ghost')&&!$('.placed');
          click('#redo');return before&&!!$('.placed');
        """)
        check('project isolation', """
          click('[data-id=qh]');
          const initial=$('#ghost').innerText.includes('门店');
          type('#line3','12V电源电路如下图所示');const blocked=!$('#ghost');
          click('[data-id=yf]');const stage=$('#ghost').innerText.includes('舞台');
          click('[data-id=bc]');return initial&&blocked&&stage&&!!$('.placed');
        """)
        check('safe raw source', """
          click('[data-mode=md]');
          type('#markdown','## 样本\\n<img src=x onerror=alert(1)>\\n![引用](shanji://qh/figure-1)');
          click('[data-mode=preview]');return !$('#preview img')&&!$('#preview .placed')&&
            $('#preview').textContent.includes('<img');
        """)
        check('reset only this project', """
          click('#reset');click('#confirm button');const initial=!!$('#ghost');
          click('[data-id=qh]');return initial&&$('#line3').value.startsWith('12V')&&!$('#ghost');
        """)
        check('quote', """
          click('#messages button');click('#confirm button');return raw().includes('> 希望入口');
        """)
        check('example and switch', """
          click('#example');const first=!!$('#ghost');click('#toggle');const off=!$('#ghost');
          click('#toggle');return first&&off&&!!$('#ghost');
        """)
    finally:
        window.close()
        app.processEvents()


if __name__ == '__main__':
    main()
