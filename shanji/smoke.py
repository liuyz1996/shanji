"""Run the desktop shell in a hidden Qt WebEngine and assert its state."""
import logging
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication


def check(window):
    def verify(result):
        passed = result == "410,548,526,300,50,6,6,true,true,true,true,true,true,true,true"
        logging.getLogger(__name__).info("smoke.result passed=%s", passed)
        print("panel, picker, projects, rows, unique, task, feedback, reopened, shortcut, F1-F4:",
              result, flush=True)
        QApplication.exit(0 if passed else 4)

    def inspect():
        window.page.runJavaScript("""(() => {
          const panel = document.querySelector('#shelf');
          const result = [panel.offsetWidth,panel.offsetHeight];
          if (projects.length || items.length || history.length || paper.value ||
              document.querySelector('#wall,#desk,#sim,#samples,#deskNote')) return 'unexpected-seed';
          // Exercise ranking and de-duplication without depending on a demo workspace.
          projects = Array.from({length:50}, (_, i) => '验收项目' + (i+1));
          pinnedIds = [0,1,2];
          usedIds = [5,3,4,8,9,6];
          syncKeys();
          render();
          sjDesktop.importText('验收示例');
          const rows = [...document.querySelectorAll('#drop .frow')];
          result.push(panel.offsetWidth,panel.offsetHeight,projects.length,rows.length,
                      new Set(rows.map(el => el.dataset.pid)).size);
          document.querySelector('#drop [data-purpose="1"]').click();
          rows[0].querySelector('[data-mode="0"]').click();
          result.push(!!items[0].todo,!document.querySelector('#toast').hidden);
          sjDesktop.showPanel();
          result.push(document.body.classList.contains('open'));
          sjDesktop.shortcutResult('passed', 'Control');
          result.push(mod === 'Control' && document.querySelector('#mod').value === mod);
          const click = selector => document.querySelector(selector).click();
          sjDesktop.importText('暂存 A');
          sjDesktop.importText('暂存 B');
          click('#drop summary');click('#drop .sj-remove');
          result.push(queued.length===1 && !!drop.querySelector('.sj-undo'));
          click('#drop .cancel');
          const sample = items[0];
          sample.captureNote = '快速检查文字';
          sample.p = -2;
          selectP(-1);go(0);click('#find');
          search.value='检查文字';search.dispatchEvent(new Event('input'));
          // The imported record is a task. It must stay out of the
          // material search and still be reachable from the task tab.
          const excluded = !document.querySelector('.sj-hit');
          go(1);click('#find');
          search.value='检查文字';search.dispatchEvent(new Event('input'));
          result.push(excluded && document.querySelector('.sj-hit mark')?.textContent==='检查文字');
          click('#inboxEntry');
          result.push(!!popup.querySelector('.sj-route[data-id="'+sample.id+'"]'));
          click('#dismiss');detail(sample);click('[data-date=tomorrow]');
          result.push(document.querySelector('#ed').value.length===10);
          return result.join(',');
        })()""", 0, verify)
    QTimer.singleShot(400, inspect)
