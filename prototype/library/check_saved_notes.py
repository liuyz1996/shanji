"""Exercise review persistence with one private WebEngine profile and synthetic data."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from check import HERE, QApplication, QTest, Stage
from check_review import Feedback
from PySide6.QtCore import QUrl
from PySide6.QtTest import QSignalSpy


class SavedNotes(Feedback):
    def open_again(self, path=None):
        view = self.stage.view
        loaded = QSignalSpy(view.loadFinished)
        if path is None:
            view.reload()
        else:
            view.load(QUrl.fromLocalFile(str(path.resolve())))
        if not loaded.wait(20000) or not loaded.at(0)[0]:
            raise AssertionError("Failed to reload test page")
        self.stage.ready(1440, 900)

    def expect_badge(self, count, reason):
        self.check(reason, f"""
            !shown('.sjr-layer') && manager &&
            shown('#annotate [data-count]') === {json.dumps(count > 0)} &&
            Number(one('#annotate [data-count]').textContent) === {count}
        """)

    def import_json(self, data):
        self.js("""
            const files = new DataTransfer();
            const json = JSON.stringify(%s);
            files.items.add(new File([json], 'example.json', {type:'application/json'}));
            const input = one('.sjr-layer input[type=file]');
            input.files = files.files;
            input.dispatchEvent(new Event('change', {bubbles:true}));
        """ % json.dumps(data))
        self.check("merged imported notes", "nodes('.sjr-item').length===2")

    def check_feed_targets(self):
        self.click('#workScene')
        self.js("const list=one('#samples');list.scrollTop=list.scrollHeight")
        QTest.qWait(100)
        self.click('#annotate')
        self.mark('[data-sample="8"]', '请核对这份报价单')
        self.click('.sjr-bar .sjr-primary')
        self.js("one('#samples').scrollTop=0")
        self.click('#annotate')
        self.check('no stale box on a different message after scrolling',
                   "!shown('.sjr-pin') && !shown('.sjr-box')")
        self.mark('#draft', '选中这一段')
        self.open_again()
        self.stage.ready(390, 780)
        self.click('#annotate [data-count]')
        self.check('number badge opens both reviews directly',
                   "nodes('.sjr-item').length===2")
        self.click('.sjr-item button')
        self.check('locate the spreadsheet in a narrow, scrolled stream', """
          (()=>{const box=one('.sjr-box:not([hidden])')?.getBoundingClientRect(),
              r=one('[data-sample="8"]').getBoundingClientRect(),
              list=one('#samples').getBoundingClientRect();
            return box && r.top>=list.top-1 && r.bottom<=list.bottom+1 &&
              Math.abs(box.top-r.top)<5 && one('.sjr-text').value.includes('报价单') &&
              one('#toggleDraft').getAttribute('aria-expanded')==='false';})()
        """)
        self.click('.sjr-editor .sjr-close')
        self.locate(1)
        self.check('a wide document target expands and lines up on mobile', """
          (()=>{const box=one('.sjr-box:not([hidden])')?.getBoundingClientRect();
            return box && shown('#draft') && one('#toggleDraft').getAttribute('aria-expanded')==='true' &&
              Math.abs(box.top-one('#draft').getBoundingClientRect().top)<5 &&
              one('.sjr-text').value==='选中这一段';})()
        """)
        self.finish()
        self.click('#workScene')
        self.check('exiting restores the collapsed document and original feed position',
                   "shown('#samples') && !shown('#draft') && one('#samples').scrollTop===0")
        self.click('#toggleDraft')
        self.stage.ready(1440, 900)
        self.click('#annotate')
        self.mark('[data-sample="5"]', '邮件标题')
        self.stage.ready(390, 780)
        self.locate(2)
        self.check('mobile switch and actual list presentation agree after a width change', """
          shown('#samples') && !shown('#draft') && one('#toggleDraft').textContent==='展开文档' &&
          one('#toggleDraft').getAttribute('aria-expanded')==='false' && shown('.sjr-box')
        """)
        self.finish()
        self.check('exiting restores the previously open document',
                   "shown('#draft') && !shown('#sourceApp') && one('#toggleDraft').textContent==='收起文档'")

    def check_legacy_and_conflict(self, data):
        self.click('#annotate')
        self.click('.sjr-list')
        legacy = data['notes'][0]
        legacy['context'].update(scene='files', sceneName='文件', sample='0')
        data['notes'] = [legacy]
        self.js("""
            const dt=new DataTransfer();
            dt.items.add(new File([JSON.stringify(%s)],'previous.json',{type:'application/json'}));
            const input=one('.sjr-file');
            input.files=dt.files;
            input.dispatchEvent(new Event('change'));
        """ % json.dumps(data))
        self.check('older click-to-import payload opened', "nodes('.sjr-item').length===1")
        self.click('.sjr-item button')
        self.check('old copies can locate chat captured from the file tab',
                   "opened && shown('.sjr-editor') && volts(one('#capText')) && shown('.sjr-pin')")
        self.js("""
           const key=Object.keys(localStorage).find(k=>k.includes(location.pathname));
           const current=JSON.parse(localStorage.getItem(key));
           current.notes[0].comment='来自另一个窗口';
           localStorage.setItem(key,JSON.stringify(current));
        """)
        self.input('.sjr-text','当前窗口的修改')
        self.click('.sjr-editor .sjr-primary')
        self.check('a stale page cannot overwrite a more recent review', """
             shown('.sjr-storage.sjr-warning') && one('.sjr-storage').textContent.includes('另存') &&
             JSON.stringify(localStorage).includes('来自另一个窗口') &&
             !JSON.stringify(localStorage).includes('当前窗口的修改')
        """)
        self.click('.sjr-list')
        exported=json.loads(self.receive('.sjr-download').read_text(encoding='utf-8'))
        assert exported['notes'][0]['comment']=='当前窗口的修改'
        self.passed += 1
        print('OK stale window can export its own feedback')

    def exercise(self):
        self.expect_badge(0, "clean private profile")
        self.click('#workScene')
        self.input('#draft', 'TEST_DRAFT_932')
        self.click('#launchCapture')
        self.input('#capQuery', 'TEST_QUERY_722')
        self.click('#annotate')
        self.mark('.cap-input', '输入框有些窄')
        self.open_again()
        self.expect_badge(1, "reload restores the badge without entering review")
        self.check("no private text persisted", """
            !/TEST_DRAFT_932|TEST_QUERY_722/.test(JSON.stringify(localStorage)) &&
            !one('#draft').value.includes('TEST_DRAFT_932')
        """)
        self.click('#annotate')
        self.locate(0)
        self.check("locate saved annotation without private query", """
            opened && !query.value && one('.sjr-text').value==='输入框有些窄'
        """)
        self.input('.sjr-text', '输入框可以加宽')
        self.click('.sjr-editor .sjr-primary')
        self.open_again()
        self.expect_badge(1, "edit does not duplicate")
        self.click('#annotate')
        self.click('.sjr-list')
        self.check("edit survived reload", "one('.sjr-opinion').textContent==='输入框可以加宽'")
        data = json.loads(self.receive('.sjr-download').read_text(encoding='utf-8'))
        data['notes'].append(dict(data['notes'][0], comment='再试一次'))
        self.import_json(data)
        self.open_again()
        self.expect_badge(2, "merged JSON survives reload")
        self.click('#annotate')
        self.click('.sjr-list')
        self.check("deduplicated and restored opinions", """
            nodes('.sjr-opinion').map(e=>e.textContent).join('|')==='输入框可以加宽|再试一次'
        """)

        # A second URL with identical page bytes must not gain access to the first review.
        self.open_again(self.work / 'second.html')
        self.expect_badge(0, "same HTML at another location has separate notes")
        self.click('#annotate')
        self.mark('.searchBox', '仅第二份可见')
        self.open_again(self.work / 'first.html')
        self.expect_badge(2, "opening the first path restores its notes")
        for remaining in (1, 0):
            self.click('#annotate')
            self.locate(0)
            self.click('.sjr-remove')
            self.click('.sjr-remove')
            self.open_again()
            self.expect_badge(remaining, f"remove survives reload, {remaining} left")
        self.open_again(self.work / 'second.html')
        self.expect_badge(1, "removals isolated by path")
        self.click('#annotate')
        self.click('.sjr-list')
        self.check("other page kept its own comment", "one('.sjr-opinion').textContent==='仅第二份可见'")

        self.open_again(self.work / 'targets.html')
        self.check_feed_targets()
        self.open_again(self.work / 'previous.html')
        self.check_legacy_and_conflict(data)

    def check_unavailable(self, denied):
        if denied:
            from PySide6.QtWebEngineCore import QWebEngineSettings
            self.stage.page.settings().setAttribute(QWebEngineSettings.WebAttribute.LocalStorageEnabled, False)
            self.open_again()
            self.check("disabled storage leaves the manager unobstructed", "!shown('.sjr-storage') && manager")
        else:
            self.js("""
                Storage.prototype.setItem = () => {throw new DOMException('Test quota','QuotaExceededError')};
            """)
        self.click('#annotate')
        self.mark('.searchBox', '存储空间不足时也不丢失')
        self.check("visible failed-save warning and export advice", """
            (() => {
                const feedback = ['.sjr-layer', '#lab', '[role=status]', '[role=alert]']
                    .flatMap(selector => nodes(selector).map(el => el.innerText)).join(' ');
                return /未保存|未能|仅.*(?:本页|当前|本次|此页)|失败|无法|不可用|不足|未写入|不能|暂存/.test(feedback)
                    && /另存|导出/.test(feedback);
            })()
        """)
        self.click('.sjr-list')
        data = json.loads(self.receive('.sjr-download').read_text(encoding='utf-8'))
        if [note['comment'] for note in data['notes']] != ['存储空间不足时也不丢失']:
            raise AssertionError("Could not export unsaved note under quota error")
        self.passed += 1
        print("OK export remains available when storage fails")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('html', type=Path, nargs='?', default=HERE / 'index.html')
    parser.add_argument('--temp-root', type=Path, help='Optional private test directory')
    args = parser.parse_args()
    with TemporaryDirectory(prefix='Shanji-SavedNotes-', dir=args.temp_root) as folder:
        os.environ.update(LOCALAPPDATA=folder, APPDATA=folder, TEMP=folder, TMP=folder)
        work = Path(folder)
        for name in ('first.html', 'second.html', 'targets.html', 'previous.html'):
            copyfile(args.html, work / name)
        app = QApplication([])
        stage = Stage(work / 'first.html', 1440, 900, offscreen=True)
        try:
            if not stage.page.profile().isOffTheRecord():
                raise AssertionError("Expected an isolated profile")
            demo = SavedNotes(stage, work)
            demo.exercise()
            stage.assert_clean()
            passed = demo.passed
        finally:
            stage.close()
            app.processEvents()

        # Each failure case retains unsaved notes and must not navigate away from them.
        for denied in (True, False):
            output = work / ('blocked' if denied else 'quota')
            output.mkdir()
            page = Stage(work / 'first.html', 1440, 900, offscreen=True)
            try:
                failing = SavedNotes(page, output)
                failing.check_unavailable(denied)
                page.assert_clean()
                passed += failing.passed
            finally:
                page.close()
                app.processEvents()
        print(passed, 'saved note checks passed')


if __name__ == '__main__':
    main()
