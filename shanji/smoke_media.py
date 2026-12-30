"""Exercise a packaged screenshot picker with a generated image and isolated store."""
import json
import logging
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtCore import QMimeData, QPoint, QTimer
from PySide6.QtGui import QImage

from .desktop.window import Desktop
from .services.clipboard import prepare, snapshot
from .storage.workspace import Workspace

log = logging.getLogger(__name__)

_EXERCISE = """
(() => {
  const select = s => document.querySelector(s);
  if (window.smokeSent) {
    return select('#toast .sj-receipt-photo')?.naturalWidth === 175 ? 'done' : 'waiting';
  }
  const img = select('#drop .sj-thumbnail img');
  // naturalWidth is available before the load handler enables zoom. Wait
  // for the same actionable button a person would click in the picker.
  if (!img?.complete || !img.naturalWidth || img.closest('button').disabled) return 'waiting';
  if (img.naturalWidth !== 175 || img.naturalHeight !== 91 || items.length) return 'image';
  const field = select('#drop .fsearch input');
  const press = key => field.dispatchEvent(new KeyboardEvent('keydown', {key,bubbles:true,cancelable:true}));
  select('#drop .sj-shot-switch').click();
  field.value = '宏达商物';
  field.dispatchEvent(new Event('input'));
  if (!select('#drop .fgtitle')?.textContent.includes('Tab')) return 'suggestion';
  press('Tab');
  if (field.value !== '宏达商务' || items.length) return 'completion';
  select('#drop .sj-thumbnail').click();
  if (!select('#drop .sj-zoom')) return 'zoom';
  select('#drop .sj-zoom').click();
  if (field.value !== '宏达商务') return 'draft';
  window.smokeSent = true;
  press('Enter');
  return 'waiting';
})()
"""


def _exercise(app, store, image):
    mime = QMimeData()
    mime.setImageData(image)
    window = Desktop(smoke=True, store=store)
    deadline = QTimer(window)
    deadline.setSingleShot(True)
    def fail(reason):
        log.error("media.smoke passed=False stage=%s", reason)
        app.exit(9)

    deadline.timeout.connect(lambda: fail("timeout"))

    def poll():
        window.page.runJavaScript(_EXERCISE, 0, evaluate)

    def evaluate(state):
        if state == 'done' and len(store.data['items']) == 1:
            app.exit(0)
        elif state != 'waiting' and state != 'done':
            stages = ('image', 'suggestion', 'completion', 'zoom', 'draft')
            fail(state if state in stages else "script")
        else:
            QTimer.singleShot(70, poll)

    def opened():
        window.import_text(prepare(snapshot(mime)), QPoint(100, 100), focus=False)
        QTimer.singleShot(120, poll)

    window.loaded.connect(opened)
    deadline.start(30000)
    code = app.exec()
    deadline.stop()
    window.hide()
    return code


def check(app):
    """Round-trip one generated image. No user library, clipboard or global input."""
    app.setQuitOnLastWindowClosed(False)
    image = QImage(175, 91, QImage.Format_RGB32)
    image.fill(0xff12658b)
    with TemporaryDirectory(prefix="Shanji-preview-check-") as temporary:
        folder = Path(temporary) / 'isolated'
        store = Workspace(folder)
        try:
            store.save(json.dumps(dict(
                version=1, projects=['宏达门禁', '宏达商务'], project=-1, tab=0, items=[],
                history=[], serial=1, pinnedIds=[0, 1], usedIds=[], mod='Alt',
                captureMode='double', paper='', autoHide=False)))
            code = _exercise(app, store, image)
        finally:
            store.close()
        if code:
            return code
        reopened = Workspace(folder)
        try:
            row, = reopened.data['items']
            saved = QImage(str(reopened.resolve(row['attachment'])))
            success = (row['p'] == 1 and row['src'] == '截图' and saved.size() == image.size()
                       and saved.pixel(0, 0) == image.pixel(0, 0) and 'img' not in row
                       and len(reopened.data['projects']) == 2)
        finally:
            reopened.close()
    log.info("media.smoke passed=%s", success)
    return 0 if success else 9
