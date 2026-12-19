"""Verify the isolated manual collection prototype. No filesystem or clipboard inputs."""
import json
import os
from pathlib import Path
import tempfile

from PySide6.QtCore import Qt, QUrl
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication


def verify():
    app = QApplication([])
    view = QWebEngineView()
    profile = QWebEngineProfile(view)
    page = QWebEnginePage(profile, view)
    view.setPage(page)
    view.setWindowFlag(Qt.WindowTransparentForInput, True)
    view.setAttribute(Qt.WA_ShowWithoutActivating)
    view.setWindowOpacity(0)
    view.resize(1280, 800)
    loaded = QSignalSpy(view.loadFinished)
    view.show()
    view.load(QUrl.fromLocalFile(str(Path(__file__).resolve().with_name("index.html"))))
    assert loaded.wait(15000) and loaded.at(0)[0]
    QTest.qWait(300)
    tests = []

    def check(name, code):
        result = []
        helpers = """
          const $=s=>document.querySelector(s),all=s=>[...document.querySelectorAll(s)];
          const tap=s=>$(s).click(),sample=n=>tap('[data-sample="'+n+'"]');
          const enter=(s,v)=>{$(s).value=v;$(s).dispatchEvent(new Event('input',{bubbles:true}))};
          const find=s=>enter('#query',s);
          const key=(s,k,opts={})=>$(s).dispatchEvent(new KeyboardEvent(
            'keydown',{key:k,bubbles:true,cancelable:true,...opts}));
          const count=()=>all('.rec').length;
        """
        page.runJavaScript("JSON.stringify((()=>{" + helpers + code + "})())", 0, result.append)
        for _ in range(250):
            QTest.qWait(10)
            if result:
                break
        assert result and result[0] and json.loads(result[0]) is True, (name, result)
        tests.append(name)
        print(name, "OK")

    try:
        check("no implicit scope", """
          return !count() && !$('#copy') && !$('.row[data-choice]') && !!$('#begin');
        """)
        check("all three selected explicitly", """
          find('验收资料');tap('#begin');all('.scope input').forEach(n=>n.click());
          tap('#applyScope');return all('[data-choice]').length===3 &&
            new Set(all('[data-choice] small').map(n=>n.textContent)).size===3;
        """)
        check("IME Enter ignored", """
          key('#query','Enter',{isComposing:true});return !count()&&!!$('#query');
        """)
        check("same name directory selection", """
          key('#query','ArrowDown');key('#query','Enter');
          return count()===1 && $('.rec').textContent.includes('青禾门店') &&
            $('.rec').textContent.includes('仅关联');
        """)
        check("undo", "tap('#undo');return !count();")
        check("copy limits", """
          const modes=[0,1,2,3,4,5].map(n=>{sample(n);return !!$('#copy')});
          return JSON.stringify(modes)==='[false,false,true,true,false,false]';
        """)
        check("one MB default link and opt-in copy", """
          sample(3);if($('#copy').checked)return false;
          tap('#copy');tap('[data-use="1"]');find('验收资料');tap('#save');
          return count()===1&&$('.rec').textContent.includes('待办')&&$('.rec').textContent.includes('副本');
        """)
        check("new folder requires confirmation", """
          sample(1);find('施工纪要');key('#query','Enter');tap('#next');
          return count()===1 && $('#next').textContent.includes('确认新建');
        """)
        check("cancel folder creation", """
          tap('#cancel');sample(1);find('施工纪要');return !all('[data-choice]').length;
        """)
        check("invalid name", """
          tap('#new');enter('#leaf','../越界');tap('#next');return !!$('#error').textContent;
        """)
        check("confirm new folder", """
          enter('#leaf','新建纪要');tap('#next');tap('#next');
          return count()===2 && $('.rec').textContent.includes('新建纪要');
        """)
        check("undo retains simulated folder", """
          tap('#undo');sample(1);find('新建纪要');return count()===1&&all('[data-choice]').length===1;
        """)
        check("Alt click, WeChat and ordinary projects", """
          tap('[data-source="1"]');$('[data-sample="6"]').dispatchEvent(new MouseEvent('click',
            {altKey:true,bubbles:true}));tap('[data-mode="project"]');tap('[data-use="2"]');tap('#save');
          return $('.rec').textContent.includes('收藏')&&$('.rec').textContent.includes('12V');
        """)
        check("mail, web, cancel", """
          tap('[data-source="2"]');sample(9);tap('#save');tap('[data-source="3"]');
          sample(12);key('#query','Escape');return count()===3&&!$('#query');
        """)
        check("synthetic drop, no system data", """
          const dt=new DataTransfer();
          $('[data-sample="12"]').dispatchEvent(new DragEvent('dragstart',{bubbles:true,dataTransfer:dt}));
          $('#picker').dispatchEvent(new DragEvent('drop',{bubbles:true,cancelable:true,dataTransfer:dt}));
          tap('#save');return count()===4 && $('.rec').textContent.includes('波形');
        """)
        for width in (1280, 960, 768, 740, 420, 390, 320):
            view.resize(width, 810)
            QTest.qWait(80)
            check(f"width {width}", """
              tap('#reset');tap('#scope');all('.scope input').forEach(n=>n.click());tap('#applyScope');
              find('验收资料');
              return document.documentElement.scrollWidth<=innerWidth &&
                [$('#list'),$('#picker'),$('#use'),$('#sources')].every(n=>n.scrollWidth<=n.clientWidth+1);
            """)
        print(len(tests), "checks passed")
    finally:
        view.close()
        app.processEvents()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as root:
        os.environ.update(LOCALAPPDATA=root, APPDATA=root)
        verify()
