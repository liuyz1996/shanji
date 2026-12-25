"""Offline capture routing checks. Run with -B and optionally a local HTML path.

Each scenario starts from a clean page with the embedded sample projects.
No client process, OS clipboard, desktop files or Windows shortcuts are used.
"""
import argparse
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from regression import LightDesktop, PAGE


class Routes(LightDesktop):
    def __init__(self, folder, page_path):
        super().__init__(folder)
        self.page_path = page_path

    def fresh(self):
        # Confirm the floating window is ready, then use the full project list
        # for the existing routing scenarios, including standalone HTML copies.
        super().fresh(self.page_path)

    def floating_route(self):
        self.shrink()
        before = self.records()
        self.js("fill('#quick','输入到一半的草稿')")
        self.take('mail')
        self.edit('宏达门禁')
        self.enter()
        saved = self.receipt('宏达', '门禁')
        self.floating_size()
        assert set(self.records()) == set(before) | {saved}
        assert self.js("return el('#quick').value") == '输入到一半的草稿'
        self.expand()
        assert saved in self.records()
        assert self.js("return el('#quick').value") == '输入到一半的草稿'

    def edit(self, text):
        self.js(f"fill(field,{json.dumps(text)})")

    def enter(self, ctrl=False):
        self.js("key(field,'Enter',{ctrlKey:" + json.dumps(ctrl) + "})")

    def pending(self):
        result = self.js("""
          return [shown('#drop'),shown(field),shown('#newFolderForm'),
                  shown('#toast [data-act=view-saved]'),el('#toast').innerText];
        """)
        assert result[:4] == [True, True, False, False], result

    def receipt(self, *words):
        saved, text, closed = self.js("""
          const b=el('#toast [data-act=view-saved]');
          return [visible(b) && b.dataset.id,el('#toast').innerText,!shown('#drop')];
        """)
        assert closed and saved and all(word in text for word in words), (words, text)
        return saved

    def verify_saved(self, *words):
        saved = self.receipt(*words)
        self.js("act('view-saved','#toast')")
        assert saved in self.records(), (saved, self.records())
        return self.js("return el('#manager .category [aria-pressed=true]').dataset.id")

    def empty(self, source):
        # The customer at the top of the pinned list is not the current client.
        self.js("click('.file-tab[data-id=\"1\"]')")
        before = self.records()
        self.take(source)
        assert self.js("return el(field).value") == ''
        self.enter()
        self.pending()
        assert self.records() == before

    def ambiguous(self, query, folder=False):
        self.take('bom' if folder else 'message')
        self.edit(query)
        before = self.records()
        self.enter()
        self.pending()
        assert self.records() == before
        # Select by displayed project names, independent of ranking and recency.
        candidates = self.js("""
          const rows=all('#capturePick .pick-name, #dirs .dir').filter(visible);
          const names=rows.map(row=>row.innerText);
          const exact=rows.find(row=>row.innerText.includes('恒大') &&
                                     row.innerText.includes('商务'));
          if(exact)exact.click();
          return names;
        """)
        for name in ('恒大', '宏达'):
            assert any(name in s and '商务' in s for s in candidates), candidates
        assert self.verify_saved('恒大', '商务') == 'data'

    def exact(self):
        self.take('mail')
        self.edit('宏达商务')
        self.enter()
        assert self.verify_saved('宏达', '商务') == 'data'

    def switch_mode(self, from_folder):
        self.take('bom' if from_folder else 'message')
        self.edit('恒大商务')
        for folder in (not from_folder, from_folder):
            if folder:
                self.js("click('#capturePick .light-folder')")
            else:
                self.js("act('by-project','#capturePick')")
            current = self.js("return [shown('#folderQuery'),el(field).value]")
            assert current == [folder, '恒大商务'], current
        self.enter()
        assert self.verify_saved('恒大', '商务') == 'data'

    def cancel_creation(self):
        self.take('bom')
        self.edit('宏达物料交期01')
        self.enter(ctrl=True)
        assert self.js("return shown('#newFolderForm')")
        # Exercise the asynchronous cleanup while the confirmation is open.
        QTest.qWait(320)
        self.js('esc()')
        self.pending()
        assert self.js("return shown('#capturePick [data-purpose=data][aria-pressed=true]')")
        self.edit('宏达门禁')
        self.enter()
        actual = self.verify_saved('宏达', '门禁')
        assert actual == 'data', actual

    def nested_folder(self):
        self.take('bom')
        self.edit('宏达科技 / 商务 / 大采购')
        self.enter()
        parent, child = self.js("""
          return [el('#parent-dir')?.selectedOptions[0]?.textContent,el('#dir-name')?.value];
        """)
        assert child == '大采购', (parent, child)
        self.js("el('#newFolderForm').requestSubmit()")
        assert parent and '宏达' in parent and '商务' in parent, (parent, child)
        assert self.verify_saved('宏达', '商务', '大采购') == 'data'

    def distinct_company(self):
        self.take('message')
        self.edit('宏达电子')
        self.enter()
        self.receipt('宏达电子')
        assert self.js("return !el('#toast').innerText.includes('宏达科技')")
        # The new company must still be independently searchable on the next import.
        self.take('mail')
        self.edit('宏达电子')
        self.enter()
        assert self.verify_saved('宏达电子') == 'data'
        assert self.js("return !el('.project-name').innerText.includes('宏达科技')")

    def only_one_child(self):
        # Even a unique leaf cannot resolve a duplicated customer abbreviation.
        self.take('message')
        self.edit('宏达电子')
        self.enter()
        self.receipt('宏达电子')
        self.take('mail')
        for query in ('宏达商物', '宏达 / 门禁', '宏达 / 商务'):
            self.edit(query)
            self.enter()
            self.pending()
        self.js("key(field,'Tab')")
        selected=self.js("return el(field).value")
        assert '宏达科技' in selected and '商务' in selected, selected
        self.enter()
        self.receipt('宏达科技','商务')

    def distinguish_folders(self):
        for company, source in [('宏达科技', 'message'), ('恒大电子', 'lock')]:
            self.take(source)
            self.edit(company + ' / 商务 / 测试单')
            self.enter()
            self.receipt(company[:2], '商务', '测试单')
        self.take('bom')
        self.edit('测试单')
        # Read rendered text, not title attributes or hidden breadcrumbs.
        labels = self.js("return all('#dirs .dir').filter(visible).map(n=>n.innerText)")
        for company in ('宏达', '恒大'):
            assert any(company in s and '测试单' in s for s in labels), labels
        self.js("all('#dirs .dir').find(n=>n.innerText.includes('宏达')).click()")
        self.verify_saved('宏达', '商务', '测试单')

    def excerpts(self):
        for fragment in ('12V', '重新报价'):
            proof = self.js("""
              const word=""" + json.dumps(fragment) + """;
              const text=el('.source-row[data-source=message] .sample-text');
              if(!visible(text)||!text.innerText.includes(word))return 'source missing';
              const range=document.createRange(),s=window.getSelection();
              const walker=document.createTreeWalker(text,NodeFilter.SHOW_TEXT);
              let n;
              while((n=walker.nextNode())){
                const i=n.data.indexOf(word);
                if(i<0)continue;
                range.setStart(n,i);range.setEnd(n,i+word.length);
                s.removeAllRanges();s.addRange(range);
                text.dispatchEvent(new PointerEvent('pointerdown',{
                  button:2,buttons:2,pointerType:'mouse',altKey:true,bubbles:true,cancelable:true,
                  clientX:text.getBoundingClientRect().left+6,clientY:text.getBoundingClientRect().top+6
                }));
                return el('#previewPane p')?.innerText;
              }
              return 'selection missing';
            """)
            assert proof == fragment, (fragment, proof)
            self.edit('宏达门禁')
            self.enter()
            saved = self.receipt('宏达', '门禁')
            assert saved in self.records()


CASES = {
    'floating-route': ('floating_route',),
    'empty-project': ('empty', 'mail'),
    'empty-folder': ('empty', 'bom'),
    'initials': ('ambiguous', 'hdsw'),
    'same-name': ('ambiguous', '商务'),
    'same-folder': ('ambiguous', '商务', True),
    'explicit': ('exact',),
    'to-project': ('switch_mode', True),
    'to-folder': ('switch_mode', False),
    'cancel': ('cancel_creation',),
    'nested': ('nested_folder',),
    'company': ('distinct_company',),
    'breadcrumbs': ('distinguish_folders',),
    'single-child': ('only_one_child',),
    'excerpts': ('excerpts',),
}


def main():
    if not __debug__:
        raise RuntimeError('Run without -O to enable assertions')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('html', type=Path, nargs='?', default=PAGE)
    parser.add_argument('--case', action='append', choices=CASES, dest='cases')
    args = parser.parse_args()
    target = args.html.resolve(strict=True)
    failed = []
    with TemporaryDirectory(prefix='SJ-PickerCheck-') as folder:
        os.environ.update(APPDATA=folder, LOCALAPPDATA=folder, TEMP=folder, TMP=folder)
        app = QApplication([])
        test = Routes(folder, target)
        try:
            for name in args.cases or CASES:
                method, *params = CASES[name]
                try:
                    test.fresh()
                    getattr(test, method)(*params)
                    assert not test.page.errors, test.page.errors
                except (AssertionError, RuntimeError) as exc:
                    print('FAIL', name, str(exc)[:300], flush=True)
                    failed.append(name)
                else:
                    print('PASS', name, flush=True)
        finally:
            test.view.hide()
            test.view.deleteLater()
            QTest.qWait(160)
            app.quit()
    if failed:
        raise SystemExit('Failed routes: ' + ', '.join(failed))


if __name__ == '__main__':
    main()
