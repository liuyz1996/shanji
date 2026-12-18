"""Test the frozen offline prototype in an isolated WebEngine. No native hooks."""

import json
from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt, QUrl, QPoint, QRect
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
from PySide6.QtTest import QSignalSpy, QTest

app = QApplication([])
view = QWebEngineView()


class Page(QWebEnginePage):
    def javaScriptConsoleMessage(self, level, msg, line, source):
        print(level, line, str(msg)[:230], flush=True)


profile = QWebEngineProfile(view)
page = Page(profile, view)
view.setPage(page)
view.setWindowFlag(Qt.WindowTransparentForInput, True)
view.setAttribute(Qt.WA_ShowWithoutActivating)
view.setWindowOpacity(0)
view.resize(1280, 816)
spy = QSignalSpy(view.loadFinished)
view.show()
view.load(QUrl.fromLocalFile(str(Path(r"prototype/standalone.html").absolute())))
assert spy.wait(15000) and spy.at(0)[0]
QTest.qWait(520)


def js(s):
    r = []
    page.runJavaScript("JSON.stringify((()=>{" + s + "})())", 0, r.append)
    for _ in range(120):
        if r:
            if r[0]:
                return json.loads(r[0])
            return
        QTest.qWait(12)
    raise RuntimeError("JS callback timed out")


def run(step, code):
    result = js(
        """const $=s=>document.querySelector(s),all=s=>[...document.querySelectorAll(s)],click=s=>$(s).click(),input=(s,v)=>{$(s).value=v;$(s).dispatchEvent(new Event('input'))};try{"""
        + code
        + "}catch(e){return 'ERROR: '+e+' '+e.stack.slice(0,180)}"
    )
    print(step, result)
    assert result is True


run(
    "Local resources",
    """return [...document.fonts].some(f=>f.status==='loaded')&&[...document.images].every(img=>img.naturalWidth>0)""",
)
run(
    "F1 remove",
    """click('#batch summary');input('#finder input','客户');click('.sj-entry:nth-child(2) .sj-remove');
    return $('#batch').open && $('#batch summary').textContent.startsWith('2')&&!$('.sj-size[data-size="176 KB"]')&&$('#finder input').value==='客户'""",
)
run(
    "F1 undo",
    """click('.sj-undo');return !!$('.sj-size[data-size="176 KB"]') && all('.sj-entry').length===3""",
)
run(
    "F1 submit",
    """click('.sj-entry:nth-child(2) .sj-remove'); click('[data-to="1"][data-mode="1"]');
    return all('#list .record').length===3 && $('#list').textContent.includes('248 KB') && !$('#list').textContent.includes('176 KB')""",
)
run(
    "F2 search",
    """click('[data-scene=find]'); return all('.sj-hit mark').length===3&&$('.sj-hit mark').textContent==='蓝底'""",
)
run(
    "F2 scope",
    """click('[data-cmd=expand]');return all('.sj-hit mark').length===4 && $('#recordSearch input').value==='蓝底'""",
)
run(
    "F2 details",
    """click('.sj-hit');return $('#dialog').textContent.includes('外发前先换成蓝底')""",
)
run(
    "F3 move",
    """click('[data-scene=inbox]');click('#inboxEntry');click('.sj-route');click('[data-to="0"]');return $('.sj-badge').textContent==='1'""",
)
run(
    "F3 undo",
    """click('#notice [data-cmd=undo]');return $('.sj-badge').textContent==='2'""",
)
run(
    "F4 date",
    r"""click('[data-scene=task]');click('[data-date=tomorrow]');const d=$('#ed').value;click('[data-cmd=saveTask]');return /^\d{4}-\d\d-\d\d$/.test(d) && $('#list').textContent.includes(d)""",
)
run(
    "F4 cancel",
    """click('[data-scene=task]');const d=$('#ed').value;click('[data-date=clear]');click('#dialog [data-cmd=close]');click('[data-scene=task]');return $('#ed').value===d""",
)
run(
    "50 projects",
    """click('#reset');click('[data-cmd=all]');for(let i=0;i<8;i++)click('[data-cmd=next]');return !!$('[data-to="49"]')""",
)
run(
    "F1 new form",
    """click('#reset');click('[data-cmd=newProject]');input('#newName','客户新增');$('#purpose').selectedIndex=2;click('#batch summary');click('.sj-remove');click('[data-cmd=create]');return $('#project').textContent==='客户新增'&&all('.record').length===2""",
)
run(
    "F1 mock drop",
    """click('#reset');const dt=new DataTransfer();dt.setData('application/x-shanji-example','3');
    $('[data-to="0"][data-mode="0"]').dispatchEvent(new DragEvent('drop',{dataTransfer:dt,bubbles:true,cancelable:true}));
    return $('#list').textContent.includes('交付说明')&&$('#project').textContent==='产品研发'""",
)
run("restore", """click('#reset');click('#batch summary');return !!$('#batch').open""")
QTest.qWait(230)

for width in [360, 390, 768, 940, 1280]:
    view.resize(width, 816)
    QTest.qWait(110)
    metrics = js(
        'const $=s=>document.querySelector(s);return [document.documentElement.scrollWidth,$("#panel").scrollWidth,$("#panel").clientWidth, $("#foot").scrollWidth-$("#foot").clientWidth]'
    )
    assert metrics[0] <= width and metrics[1] == metrics[2] and not metrics[3], metrics
    print("viewport", width, metrics)
view.close()
