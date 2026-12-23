"""Exercise the former Forms workflows on the isolated folder demo, without OS hooks."""
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication


HERE = Path(__file__).resolve().parent
FORMS = HERE.parent / 'forms'


def forms_cases():
    """Legacy check.py uses 'from pack import ...'. Keep that name local to the import."""
    previous = sys.modules.pop('pack', None)
    sys.path.insert(0, str(FORMS))
    try:
        spec = spec_from_file_location('forms_cases', FORMS / 'check.py')
        module = module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.Tests
    finally:
        sys.path.pop(0)
        sys.modules.pop('pack', None)
        if previous is not None:
            sys.modules['pack'] = previous


class Regression(forms_cases()):
    def context(self):
        self.go('desk')
        result = self.js("""
          const doc=el('#draft');
          fill('#draft','青禾项目的文档草稿');doc.focus();doc.setSelectionRange(2,6);
          act('take','.message-stack');
          const before=[el(field).placeholder.includes('50'),document.activeElement===el(field),
            all('.pinned-group .pick-row').length,all('.recent-group .pick-row').length,
            new Set(all('#capturePick .pick-row').map(r=>r.dataset.id)).size];
          click('.pick-all');const count=all('.pick-row').length;click('.pick-all');
          fill(field,'hdsw');const match=shown('#capturePick [data-id="7"]');
          fill(field,'宏达商务');const exact=el('#capturePick .pick-row').dataset.id;
          fill(field,'宏达商物');const fuzzy=shown('.pick-results.fuzzy');
          key(field,'Tab');const proposal=el(field).value;
          key(field,'Enter');
          return [...before,count,match,exact,fuzzy,proposal,el('#stage').dataset.scene,
            el('#toast').textContent.includes('宏达科技 › 商务'),document.activeElement===doc,
            doc.value,doc.selectionStart,doc.selectionEnd];
        """)
        assert result == [True, True, 3, 3, 6, 50, True, '7', True, '宏达科技 / 商务',
                          'desk', True, True, '青禾项目的文档草稿', 2, 6], result
        saved = self.js("""
          act('view-saved','#toast');
          return [title(),el('#library').textContent.includes('请按新方案')];
        """)
        assert saved == ['商务', True], saved
        self.js("act('reset');act('reset-yes','#sheet')")
        print('Selection, 50 destinations, 3+3, spelling and handoff passed', flush=True)

    def navigation(self):
        self.go('folder')
        values = self.js("""
          click('.file-tab[data-id="1"]');
          const a=title();click('.file-tab[data-id="6"]');
          const b=title();nav('todo');
          const was=+el('#counter').textContent;
          act('complete','[data-record="7"]');
          const changed=+el('#counter').textContent;
          act('undo','#toast');
          const restored=+el('#counter').textContent;
          nav('star');const present=shown('#library [data-record="1"]');
          act('star','[data-record="1"]');
          const absent=!shown('#library [data-record="1"]');
          act('undo','#toast');const back=shown('#library [data-record="1"]');
          nav('history');const log=shown('.timeline');
          nav('data');act('menu','.tools');const panel=shown('#new-key');
          act('logs','#sheet');const logs=shown('.logs');esc();
          return [a,b,was-changed,restored===was,present,absent,back,log,panel,logs];
        """)
        assert values == ['智能照明', '门禁', 1, True, True, True, True, True, True, True], values
        print('Project tabs, todo count, star, undo, history, menu and logs passed', flush=True)

    def geometry(self):
        for width, height in ((1440,900), (1280,720), (820,670), (390,844), (360,720)):
            self.view.resize(width, height)
            QTest.qWait(180)
            for scene in ('folder','text','shot','file','desk'):
                self.go(scene)
                bad = self.js("""
                  const nodes=all('#manager,#drop,.pick-field,.pick-foot,.category,#scenes,'+
                    '#compose,.all-projects,.pick-results,[data-scene-btn]');
                  const clipped=nodes.filter(visible).filter(node=>{
                    const r=node.getBoundingClientRect();
                    return r.left < -1 || r.right>innerWidth+1 || r.top < -1 || r.bottom>innerHeight+1;
                  }).map(node=>[node.id||node.className,node.getBoundingClientRect().toJSON()]);
                  if(document.documentElement.scrollWidth>innerWidth+1)clipped.push('horizontal overflow');
                  if(shown('#drop') && !shown('#capturePick input'))clipped.push('no search field');
                  return clipped;
                """)
                assert not bad, (width, height, scene, bad)
            print('Layout', width, height, 'passed', flush=True)


def main():
    baseline = sys.argv[1:] == ['--baseline']
    target = (FORMS if baseline else HERE) / 'index.html'
    if not target.is_file():
        raise FileNotFoundError(target)
    with TemporaryDirectory(prefix='shanji-folder-regression-') as folder:
        os.environ.update(LOCALAPPDATA=folder, APPDATA=folder)
        app = QApplication([])
        test = Regression(folder)
        try:
            test.load(target)
            test.context()
            test.transitions()
            test.editing()
            test.gestures()
            test.navigation()
            test.geometry()
            test.docking()
            test.notes()
            assert not test.page.errors, test.page.errors
            print('Regression passed:', target.parent.name, flush=True)
        finally:
            test.view.hide()
            test.view.deleteLater()
            QTest.qWait(160)
            app.quit()


if __name__ == '__main__':
    main()
