"""Run the original UI in a hidden Qt WebEngine and assert its state."""
import logging
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication


def check(window):
    def verify(result):
        passed = result == "356,572,372,436,50,6,6,true,true,true,true"
        logging.getLogger(__name__).info("smoke.result passed=%s", passed)
        print("panel, picker, projects, rows, unique, task, feedback, reopened, shortcut:", result, flush=True)
        QApplication.exit(0 if passed else 4)

    def inspect():
        window.page.runJavaScript("""(() => {
          const panel = document.querySelector('#shelf');
          const result = [panel.offsetWidth,panel.offsetHeight];
          sjDesktop.importText('验收示例');
          const rows = [...document.querySelectorAll('#drop .frow')];
          result.push(panel.offsetWidth,panel.offsetHeight,projects.length,rows.length,
                      new Set(rows.map(el => el.dataset.pid)).size);
          rows[0].querySelector('[data-mode="1"]').click();
          result.push(!!items[0].todo,!document.querySelector('#toast').hidden);
          sjDesktop.showPanel();
          result.push(document.body.classList.contains('open'));
          sjDesktop.shortcutResult('passed', 'Control');
          result.push(mod === 'Control' && document.querySelector('#mod').value === mod);
          return result.join(',');
        })()""", 0, verify)
    QTimer.singleShot(400, inspect)
