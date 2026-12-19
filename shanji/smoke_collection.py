"""Packaged link-only collection self-check. No hooks, user files or clipboard."""
import logging
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtCore import QTimer, QPoint

from .desktop.window import Desktop
from .storage.references import LocalFile
from .storage.workspace import Workspace

log = logging.getLogger(__name__)

_STEP = """
(() => {
  if(window.testStage) return window.testStage;
  const input=document.querySelector('#folderSearch');
  if (!input || !document.querySelector('.folder-choice')) return 'waiting';
  input.value='手动收集';
  input.dispatchEvent(new Event('input'));
  const matches=document.querySelectorAll('.folder-choice');
  if(matches.length!==1 || document.querySelector('#keepSmall')) return 'invalid';
  window.testStage='saving';
  matches[0].click();
  return 'saving';
})()
"""


def check(app):
    app.setQuitOnLastWindowClosed(False)
    with TemporaryDirectory(prefix="Shanji-link-check-") as temporary:
        root = Path(temporary)
        project = root / "模拟项目" / "手动收集"
        project.mkdir(parents=True)
        source = root / "模拟图纸.pdf"
        source.write_bytes(b"%PDF-test")
        store = Workspace(root / "workspace")
        try:
            code = _exercise(app, store, source, project)
        finally:
            store.close()
        if code:
            return code
        reopened = Workspace(root / "workspace")
        try:
            row, = reopened.data["items"]
            mapping = reopened.data["folderRefs"][str(row["p"])]
            success = (Path(mapping["path"]) == project and "attachment" not in row
                       and reopened.references.source(row["sourceRef"]) == source
                       and source.read_bytes() == b"%PDF-test" and not any(project.iterdir()))
        finally:
            reopened.close()
        log.info("collection.smoke passed=%s", success)
        return 0 if success else 8


def _exercise(app, store, source, project):
    import comtypes.client as client
    from .windows import shell_view

    # Check that frozen COM bindings are available without inspecting any user window.
    if not client.GetModule("UIAutomationCore.dll").CUIAutomation or not shell_view._property_id():
        return 8
    store.references.add_root(project.parent)
    window = Desktop(smoke=True, store=store)
    attempts = 0

    def opened():
        window.import_text(LocalFile.inspect(source), QPoint(40, 60))
        QTimer.singleShot(120, poll)

    def poll():
        nonlocal attempts
        attempts += 1
        if store.data and len(store.data["items"]) == 1:
            app.exit(0)
        elif attempts >= 200:
            app.exit(8)
        else:
            window.page.runJavaScript(_STEP, 0, schedule)

    def schedule(result):
        if result == 'invalid':
            app.exit(8)
        else:
            QTimer.singleShot(90, poll)

    window.loaded.connect(opened)
    QTimer.singleShot(30000, lambda: app.exit(8))
    result = app.exec()
    window.collection.pool.waitForDone()
    window.hide()
    return result
