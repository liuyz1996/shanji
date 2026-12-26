"""Show icon candidates in isolated desktop views. Use only built-in QA records."""
import base64
import json
from pathlib import Path
import sys
import unittest

from PySide6.QtCore import QPoint
from PySide6.QtGui import QImage
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtTest import QTest

from qa import desktop_parity
from tools.render_icon import render

ROOT = Path(__file__).resolve().parents[1]
MARKS = ROOT / 'docs' / 'icons-v0.8.1'
CANDIDATES = tuple(f'{index:02d}' for index in range(1, 11))


def matches_mark(photo, expected, left, top):
    """Compare opaque samples only, ignoring the dynamic window background."""
    errors = []
    for y in range(1, expected.height(), 2):
        for x in range(1, expected.width(), 2):
            sample = expected.pixelColor(x, y)
            if sample.alpha() < 248:
                continue
            pixel = photo.pixelColor(left + x, top + y)
            errors.extend(abs(a - b) for a, b in zip(sample.getRgb()[:3], pixel.getRgb()[:3], strict=True))
    return bool(errors) and sum(errors) < 26 * len(errors)


class IconScenes(desktop_parity.PanelComparison):
    """Render with the real shell and the same fixtures as the previous release."""

    def set_mark(self, key):
        raw = (MARKS / f'{key}.svg').read_bytes()
        url = 'data:image/svg+xml;base64,' + base64.b64encode(raw).decode('ascii')
        self.js("""
            document.querySelectorAll('#shelf .sj-mark').forEach(n=>n.src=%s);
        """ % json.dumps(url))
        QTest.qWait(180)
        self.assertTrue(self.js("""
          const marks=[...document.querySelectorAll('#shelf .sj-mark')];
          return marks.length>0 && marks.every(n=>n.complete && n.naturalWidth===256);
        """))

    def snap_mark(self, view, key):
        """An image may decode a frame before the WebEngine surface repaints."""
        name = view + '-' + key
        x, y, side, frame_width = self.js("""
          const box = el('#shelf').getBoundingClientRect();
          const mark = [...document.querySelectorAll('#shelf .sj-mark')]
              .find(n=>n.getBoundingClientRect().width>0).getBoundingClientRect();
          return [mark.left-box.left,mark.top-box.top,mark.width,box.width];
        """)
        self.assertGreaterEqual(side, 24)
        source = QSvgRenderer(str(MARKS / f'{key}.svg'))
        for _ in range(6):
            self.snap(name)
            photo = QImage(str(self.directory / f'{name}-desktop.png'))
            self.assertFalse(photo.isNull())
            scale = photo.width() / frame_width
            size = round(side * scale)
            expected = QImage.fromData(render(source, size))
            if matches_mark(photo, expected, round(x * scale), round(y * scale)):
                return
            QTest.qWait(140)
        self.fail('Screenshot contains the wrong artwork for ' + name)

    def test_compare(self):
        artwork=self.html("""
          return ['.is-board img','.is-diagram img'].map(selector=>{
            const src=el(selector),canvas=document.createElement('canvas');
            canvas.width=src.naturalWidth;canvas.height=src.naturalHeight;
            canvas.getContext('2d').drawImage(src,0,0);
            return canvas.toDataURL('image/png');
          })
        """)
        self.js('const assets='+json.dumps(artwork)+';'+desktop_parity.FIXTURES)
        QTest.qWait(390)
        self.assertTrue(self.js("""
          const mark=el('#logo .sj-mark');
          return mark.complete && mark.naturalWidth>0 && mark.src.endsWith('/ui/shanji.svg');
        """))
        for view in ('floating','library'):
            if view=='library':
                self.js("click('#sjSwitch')")
                QTest.qWait(380)
            for key in CANDIDATES:
                self.set_mark(key)
                self.snap_mark(view, key)
        # Use the actual controls and actual file format mapping. These
        # filenames never exist on disk and are not resolved to originals.
        self.js("""
          items=['项目规格书.docx','成本核算.xlsx','客户方案.pptx','原理图.pdf','会议纪要.txt',
            '结构资料.zip','桌面快捷方式.lnk'].map((name,i)=>({
              id:i+51,k:'file',p:0,src:'文件',time:'10:'+String(42-i*2),t:name,
              sub:['文档','电子表格','演示文稿','PDF 文档','文本','压缩包','快捷方式'][i]
            }));
          serial=90;
          render();
        """)
        QTest.qWait(200)
        self.assertTrue(self.js("""
          const icons=[...list.querySelectorAll('.attachmentIcon')];
          const bounds=list.getBoundingClientRect();
          return icons.length===7 && icons.every(n=>{
            const r=n.getBoundingClientRect();
            return r.width>=28 && r.top>=bounds.top && r.bottom<=bounds.bottom;
          }) && !!list.querySelector('.attachmentIcon[data-kind="shortcut"] .appGlyph');
        """))
        self.assertEqual(self.js("""
          return [...list.querySelectorAll('.attachmentIcon[data-suffix]')].map(n=>n.dataset.suffix);
        """), ['DOCX','XLSX','PPTX','PDF','TXT','ZIP'])
        self.snap('filetypes', selector='#list')
        self.js("click('#hide')")
        QTest.qWait(310)
        self.window.import_text('电源从 24V 改为 12V，请按新方案重新报价。', QPoint(320, 270))
        QTest.qWait(440)
        self.assertTrue(self.js("""
          const buttons = [...document.querySelectorAll('#drop .sj-purpose button')];
          return buttons.length===3 && buttons.every(b=>b.querySelector('.sj-glyph'));
        """))
        self.snap('quick')
        self.js("sjDesktop.dismissPicker()")


if __name__=='__main__':
    IconScenes.directory=Path(sys.argv[1]).resolve()
    IconScenes.directory.mkdir(parents=True,exist_ok=False)
    unittest.main(argv=[sys.argv[0]],verbosity=2)
