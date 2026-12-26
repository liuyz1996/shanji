"""Exercise the real Qt surface with an isolated database, without a global hook."""
import logging
import tempfile
from PySide6.QtCore import QEvent, QObject, QPoint, QSize
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from shanji.desktop.window import Desktop
from shanji.storage.workspace import Workspace


def exercise(folder):
    app = QApplication([])
    app.setQuitOnLastWindowClosed(False)
    store = Workspace(folder)
    window = Desktop(smoke=True, store=store)
    def start():
        window.smoke = False  # Exercise visibility while the test window stays transparent.
    window.loaded.connect(start)
    for _ in range(100):
        QTest.qWait(70)
        if not window.smoke and hasattr(window,'actual_pos'):
            break
    QTest.qWait(300)
    assert window.isVisible()
    home = window.actual_pos
    assert window.panel_size == QSize(410,548), window.panel_size
    def js(code):
        window.js(code)
        QTest.qWait(240)
    changes = []
    class Watch(QObject):
        def eventFilter(self, obj, event):
            if event.type() in (QEvent.Move, QEvent.Resize):
                changes.append(obj.geometry().getRect())
            return False

    watch = Watch()
    window.installEventFilter(watch)
    window.view.installEventFilter(watch)
    for tab in [1, 2, 3, 0] * 2:
        js(f"document.querySelectorAll('nav button')[{tab}].click()")
    js("document.querySelector('#pickP').click()")
    js("document.querySelector('#dismiss').click()")
    js("document.querySelector('#find').click()")
    js("document.querySelector('#find').click()")
    assert window.actual_pos == home and not changes, changes
    window.removeEventFilter(watch)
    window.view.removeEventFilter(watch)
    window.import_text("test", QPoint(30,60))
    QTest.qWait(300)
    assert window.importing
    js("document.querySelector('#drop .cancel').click()")
    assert window.isVisible() and not window.importing and window.actual_pos == home
    window.import_text("test", QPoint(80,90))
    QTest.qWait(250)
    js("document.querySelector('#drop [data-cmd=none]').click()")
    assert window.isVisible() and window.actual_pos == home and not window.importing
    assert len(store.data['items']) == 1
    js("document.querySelector('#toast').hidden=true")
    assert window.isVisible() and window.actual_pos == home
    js("document.querySelector('#windowPin').click()")
    assert window.dock.pinned
    js("""(() => { const resizeHandle = document.querySelector('[data-edge=se]');
       resizeHandle.setPointerCapture = () => {};
       const grip = resizeHandle.getBoundingClientRect();
       function resizeEvent(type, dx, dy) {
         resizeHandle.dispatchEvent(new PointerEvent(type, {pointerId:1, button:0,
           clientX:grip.x+dx, clientY:grip.y+dy, screenX:600+dx, screenY:600+dy}));
       }
       resizeEvent('pointerdown',0,0); resizeEvent('pointermove',64,-100);
       resizeEvent('pointerup',64,-100); })();""")
    assert window.dock.size == QSize(474,448), window.dock.size
    assert window.panel_size == window.dock.size, window.panel_size
    window.begin_drag('')
    window.move_panel(-home.x(), 0)
    window.end_drag(474,448)
    assert window.dock.side == 'left', window.dock.side
    assert not window.dock.can_fold()
    js("document.querySelector('#windowPin').click()")
    window.dock.tab.setWindowOpacity(0)
    from unittest.mock import patch
    with patch("shanji.desktop.docking.QCursor.pos",return_value=QPoint(900,500)):
        QTest.qWait(950)
        assert window.dock.tab.isVisible() and not window.isVisible(), (window.dock.busy,window.dock.side)
        window.dock.tab.reveal.start()
        QTest.qWait(300)
        assert window.isVisible() and not window.dock.tab.isVisible()
    js("document.querySelector('#hide').click()")
    assert not window.isVisible()
    window.reopen()
    for _ in range(40):
        QTest.qWait(50)
        if window.isVisible() and not hasattr(window, "resume_opacity") and not window.region.isEmpty():
            break
    assert window.isVisible() and not hasattr(window, "resume_opacity") and not window.region.isEmpty()
    from shanji.desktop.docking import Dock
    restored = Dock(window,store.folder)
    assert restored.size == QSize(474,448) and restored.side == 'left'
    window.hide()
    store.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.DEBUG)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory:
        exercise(directory)
