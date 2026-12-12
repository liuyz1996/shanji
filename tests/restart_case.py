"""Browser integration fixture. Never loads the default user profile."""
import logging
import sys

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from shanji.desktop.window import Desktop
from shanji.storage.workspace import Workspace

CREATE = """(() => {
  if (items.length || projects.length || history.length) return 'seed data';
  document.querySelector('#pickP').click();
  const input = document.querySelector('#projectChooser input');
  input.value = '客户交付';
  input.dispatchEvent(new Event('input'));
  document.querySelector('#projectChooser [data-cmd="create"]').click();
  document.querySelector('#pickP').click();
  document.querySelector('#projectChooser [data-pin="0"]').click();
  document.querySelector('#dismiss').click();
  sjDesktop.importText('确认合同');
  document.querySelector('#drop [data-mode="1"]').click();
  sjDesktop.showPanel();
  const task = items[0];
  if (!task.todo || task.p !== 0) return 'task';
  act(task,'check');
  act(task,'star');
  sjDesktop.shortcutResult('passed','Control');
  const image = new DataTransfer();
  const canvas = document.createElement('canvas');
  canvas.width = 3; canvas.height = 2;
  const bytes = Uint8Array.from(atob(canvas.toDataURL().split(',')[1]), c => c.charCodeAt(0));
  image.items.add(new File([bytes], '截图.png', {type:'image/png'}));
  ingest(image, 0, 0);
  const dt = new DataTransfer();
  dt.items.add(new File(['shanji'.repeat(150000)],'报告.txt',{type:'text/plain'}));
  sjDesktop.importText('比对模拟报告');
  document.querySelector('#drop [data-to="0"][data-mode="0"]').dispatchEvent(
    new DragEvent('drop',{dataTransfer:dt,bubbles:true,cancelable:true}));
  return 'ok';
})()"""

REOPEN = """(() => {
  if (projects[0] !== '客户交付' || pinnedIds[0] !== 0 || usedIds[0] !== 0) return 'projects';
  if (items.length !== 3 || !items[2].star || !items[2].done || !items[2].todo) return 'task';
  const image = document.querySelector('#list img.photo');
  if (!image || image.naturalWidth !== 3 || image.naturalHeight !== 2) return 'image';
  if (!items[0].attachment || items[0].upload || mod !== 'Control') return 'attachment';
  detail(items[0]);
  if (!popup.textContent.includes('定位副本')) return 'locate';
  if (!popup.querySelector('.capture-note')?.textContent.includes('比对模拟报告')) return 'note';
  return 'ok';
})()"""


def main():
    logging.basicConfig(level=logging.DEBUG)
    app = QApplication([])
    app.setQuitOnLastWindowClosed(False)
    store = Workspace(sys.argv[1])
    window = Desktop(smoke=True, store=store)

    def verify(result):
        if result != "ok":
            print("failed", result)
            app.exit(2)
        else:
            window.request_exit()

    def inspect():
        script = CREATE if sys.argv[2] == "create" else REOPEN
        window.page.runJavaScript(script, 0, verify)

    window.loaded.connect(lambda: QTimer.singleShot(200, inspect))
    QTimer.singleShot(15000, lambda: app.exit(9))
    code = app.exec()
    store.close()
    return code


if __name__ == "__main__":
    sys.exit(main())
