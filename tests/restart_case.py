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
  document.querySelector('#drop .sj-purpose [data-purpose="1"]').click();
  document.querySelector('#drop [data-to="0"]').click();
  sjDesktop.showPanel();
  const task = items[0];
  if (!task.todo || task.p !== 0) return 'task';
  act(task,'check');
  act(task,'star');
  detail(task);
  // Freeze only this click. A test spanning local midnight must stay deterministic.
  const Clock = window.Date;
  try {
    window.Date = class extends Clock {
      constructor(...args) { super(...(args.length ? args : [2028, 1, 28, 23, 59])); }
    };
    document.querySelector('#popup [data-date="tomorrow"]').click();
  } finally {
    window.Date = Clock;
  }
  document.querySelector('#ei').value = '重要';
  document.querySelector('#saveT').click();
  if (task.due !== '2028-02-29') return 'date selection';
  act(task,'project');
  document.querySelector('#projectChooser [data-cmd="none"]').click();
  if (task.p !== -2 || document.querySelector('#inboxEntry').hidden) return 'unfiled';
  document.querySelector('#inboxEntry').click();
  document.querySelector('.sj-route[data-id="' + task.id + '"]').click();
  document.querySelector('#projectChooser [data-to="0"]').click();
  if (task.p !== 0 || !document.querySelector('#inboxEntry').hidden) return 'routing';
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
  if (items[2].p !== 0 || !document.querySelector('#inboxEntry').hidden) return 'inbox';
  if (items[2].due !== '2028-02-29' || items[2].priority !== '重要') return 'task fields';
  const image = document.querySelector('#list img.photo');
  if (!image || image.naturalWidth !== 3 || image.naturalHeight !== 2) return 'image';
  if (!items[0].attachment || items[0].upload || mod !== 'Control') return 'attachment';
  document.querySelector('#find').click();
  const query = document.querySelector('#search input');
  query.value = '比对模拟';
  query.dispatchEvent(new Event('input'));
  const hits = document.querySelectorAll('#list article');
  if (hits.length !== 1 || Number(hits[0].dataset.id) !== items[0].id) return 'search results';
  const hit = hits[0].querySelector('.sj-hit');
  if (hit?.querySelector('mark')?.textContent !== query.value) return 'note highlight';
  hit.click();
  if (popup.hidden) return 'detail';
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
