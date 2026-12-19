"""Run from repository root with .venv Python. Synthetic page only; no actual downloads."""
import json
from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt, QUrl
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
from PySide6.QtTest import QSignalSpy, QTest


def run():
    app = QApplication([])
    view = QWebEngineView()
    profile = QWebEngineProfile(view)
    page = QWebEnginePage(profile, view)
    view.setPage(page)
    view.setWindowFlag(Qt.WindowTransparentForInput, True)
    view.setAttribute(Qt.WA_ShowWithoutActivating)
    view.setWindowOpacity(0)
    view.resize(1280, 800)
    spy = QSignalSpy(view.loadFinished)
    view.show()
    view.load(QUrl.fromLocalFile(str(Path(__file__).resolve().with_name("index.html"))))
    assert spy.wait(15000) and spy.at(0)[0]
    QTest.qWait(320)
    counter = 0

    def test(name, source):
        nonlocal counter
        response = []
        helpers = """
          const $=s=>document.querySelector(s), click=s=>$(s).click();
          const cmd=k=>click('[data-act="'+k+'"]');
          const viewItem=n=>click('#body button[data-id="'+n+'"]');
          const select=n=>click('.tile input[data-id="'+n+'"]');
          const checked=n=>$('.tile input[data-id="'+n+'"]').checked;
          const change=(s,x)=>{const n=$(s);n.value=x;n.dispatchEvent(new Event('change',{bubbles:true}));};
          const hit=n=>{const b=n.getBoundingClientRect();return n.contains(
            document.elementFromPoint(b.x+b.width/2,b.y+b.height/2));};
        """
        js = "JSON.stringify((()=>{" + helpers + source + "})())"
        page.runJavaScript(js, 0, response.append)
        for _ in range(300):
            QTest.qWait(10)
            if response:
                break
        assert response and response[0] and json.loads(response[0]) is True, (name, response)
        counter += 1
        print("OK", name)

    try:
        test("empty selection", """
          cmd('next');return $('[data-act=next]').disabled &&
          document.querySelectorAll('.tile').length===12 && !$('.report');
        """)
        test("same filenames kept, same project duplicate disabled", """
          click('#all');return checked(3)&&checked(5)&&!checked(7)&&
          $('input[data-id="7"]').disabled&&$('#foot b').textContent==='11';
        """)
        test("switch duplicate", """
          viewItem(7);cmd('swap');return checked(7)&&!checked(3)&&checked(5);
        """)
        test("boundary 1 MB and over", """
          viewItem(9);click('#copy');const limit=$('#copy').checked;
          viewItem(10);const large=!$('#copy');viewItem(8);const small=!!$('#copy');
          viewItem(12);const pdf=!$('#copy');viewItem(3);
          return limit&&large&&small&&pdf&&!$('#copy')&&$('#foot').textContent.includes('1 份内部副本');
        """)
        test("review without summary", """
          cmd('next');return !$('.ref')&&!!$('[data-act=commit]')&&
          document.querySelectorAll('.reviewrow').length===11&&!$('#copy')&&!$('#assign');
        """)
        test("back keeps draft", """
          cmd('back');viewItem(9);return $('#copy').checked&&checked(7)&&!checked(3);
        """)
        test("confirm and trace both statements", """
          cmd('next');cmd('commit');viewItem(1);const first=$('.quote').textContent.includes('上午');
          viewItem(2);return first&&$('.quote').textContent.includes('不要给门店承诺')&&
          $('#body').textContent.includes('日期不一致')&&document.querySelectorAll('.project').length===3;
        """)
        test("mark tentative, then restore", """
          change('#basis','2');const choice=$('#body').textContent.includes('人工选定')&&
          $('#body').textContent.includes('仍需核实')&&!!$('.ref[data-id="1"]');
          change('#basis','');return choice&&$('#body').textContent.includes('日期不一致');
        """)
        test("export preview without saving", """
          window.mock=null;const original=URL.createObjectURL, native=HTMLAnchorElement.prototype.click;
          try{
            URL.createObjectURL=blob=>{window.mock=blob;return 'blob:synthetic'};
            HTMLAnchorElement.prototype.click=()=>{};
            cmd('download');
          }finally{URL.createObjectURL=original;HTMLAnchorElement.prototype.click=native}
          window.mock.text().then(x=>window.report=x);return window.mock.size>0;
        """)
        test("source index", """
          return report.includes('来源索引')&&report.includes('云帆发布会')&&
            !report.includes('[3]')&&report.includes('[7]');
        """)
        test("undo and correct folder", """
          cmd('rollback');cmd('cancel');const alive=!!$('.report');
          cmd('rollback');cmd('undo');viewItem(7);change('#assign','2');
          return alive&&checked(7)&&$('#detail').textContent.includes('手动调整')&&
            $('#detail').textContent.includes('北辰控制板');
        """)
        test("scope selection and data separation", """
          cmd('clear');change('#scope','0');click('[data-key=chat]');click('#all');
          cmd('next');cmd('commit');
          return document.querySelectorAll('.ref').length===1 && !$('#body').textContent.includes('28 日') &&
                 !$('#detail').textContent.includes('28 日') && !$('#body').textContent.includes('云帆');
        """)
        test("reset", """
          cmd('reset');cmd('restart');viewItem(7);
          return !checked(7)&&$('#assign').value==='1'&&!$('.report')&&$('#foot b').textContent==='0';
        """)
        for width in (360, 390, 768, 831, 940, 1280):
            view.resize(width, 760)
            QTest.qWait(220)
            test(f"{width} choose", """
              const valid=document.documentElement.scrollWidth<=innerWidth &&
                $('#body').scrollWidth<=$('#body').clientWidth+1 && hit($('#all'));
              viewItem(1);const compact=innerWidth<=830;
              if(compact)cmd('close');
              click('#all');return valid&&hit($('[data-act=next]'));
            """)
            test(f"{width} review and cite", """
              cmd('next');const valid=hit($('[data-act=commit]'));
              cmd('commit');viewItem(2);
              const read=!!$('.quote')&&$('#detail').checkVisibility()&&
                $('#detail').scrollWidth<=$('#detail').clientWidth+1;
              if(innerWidth<=830)cmd('close');cmd('reset');cmd('restart');return valid&&read;
            """)
        print(f"{counter} checks passed")
    finally:
        view.close()
        app.processEvents()


if __name__ == "__main__":
    run()
