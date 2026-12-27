"""Capture real desktop controls with synthetic records. No user files are loaded."""

from pathlib import Path
import sys
import unittest
from PySide6.QtTest import QTest
from qa import desktop_parity

FIXTURES = """
  projects=['宏达科技 / 门禁','青禾电器 / 智能照明','恒大电子 / 门锁主板','宏达科技 / 商务','北辰 / 电源','云帆 / 蓝牙音箱'];
  pinnedIds=[0,1,2];usedIds=[3,4,5];syncKeys();
  const now=new Date();
  const stamp=[now.getFullYear(),now.getMonth()+1,now.getDate()].join('-');
  items=[
    ['门禁产品规格书.pdf','PDF · 2.1 MB'],
    ['门禁控制板 BOM V3.xlsx','XLSX · 186 KB'],
    ['12V 电源输入保护与滤波','截图 · 58 KB','img'],
    ['技术评审纪要.docx','DOCX · 96 KB'],
    ['客户汇报方案.pptx','PPTX · 8.4 MB'],
    ['第三轮试产资料.zip','ZIP · 36 MB'],
    ['样机调试记录.txt','TXT · 8 KB'],
  ].map(([t,sub,k='file'],i)=>({t,sub,k,id:i+1,src:k==='img'?'截图':'文件',
    img:k==='img'?art:undefined,time:'10:'+String(55-i*3),created:stamp,p:0,star:false}));
  serial=40;history=[];origin='';selectP(0);go(0);render();sjMotion.cancel();
"""


class FavoriteScenes(desktop_parity.PanelComparison):
    def test_compare(self):
        art = self.html("""
          const image=el('.is-diagram img'),c=document.createElement('canvas');
          c.width=image.naturalWidth;c.height=image.naturalHeight;
          c.getContext('2d').drawImage(image,0,0);
          return c.toDataURL('image/png');
        """)
        self.js("const art='" + art + "';" + FIXTURES)
        QTest.qWait(650)
        self.js("click('#sjSwitch')")
        QTest.qWait(940)
        self.snap("ordinary")
        self.js("""
          for (const id of [1,3,4]) {
            click('#list article[data-id="'+id+'"] [data-act=star]');
            go(0);
          }
          el('#toast').hidden=true;
          click('#pickP');
        """)
        self.js("""click('#projectChooser [data-folder-id="0"]'); click('#dismiss')""")
        self.assertTrue(
            self.js("return sjFolderStars.has(0) && items.filter(v=>v.star).length===3")
        )
        QTest.qWait(830)
        self.js("el('#toast').hidden=true")
        QTest.qWait(280)
        self.snap("collected")
        self.js("""
          el('.sj-folder[data-project="0"]').dispatchEvent(new PointerEvent("pointermove",
            {bubbles:true,pointerType:"mouse"}));
        """)
        QTest.qWait(720)
        self.assertTrue(self.window.peek.isVisible())
        self.assertTrue(
            self.window.peek.grab().save(str(self.directory / "preview-desktop.png"))
        )
        self.window.peek.dismiss()
        self.js("click('#pickP')")
        QTest.qWait(550)
        self.snap("chooser", selector="#popup")
        self.js("click('.sj-view-folders')")
        QTest.qWait(620)
        self.assertTrue(self.js("return !!el('#list [data-folder-open]')"))
        self.snap("favorites")
        self.js("click('#list [data-folder-open]');click('#hide')")
        QTest.qWait(670)
        self.snap("floating")
        self.js("detail(items[0])")
        QTest.qWait(550)
        self.snap("detail")
        self.js("click('#dismiss');sjDesktop.importText('请按 12V 的新方案重新报价。')")
        QTest.qWait(540)
        self.js("""click('#drop [data-purpose="2"]')""")
        QTest.qWait(440)
        self.snap("quick")
        self.js("click('#drop .cancel')")


if __name__ == "__main__":
    FavoriteScenes.directory = Path(sys.argv[1]).resolve()
    FavoriteScenes.directory.mkdir(parents=True, exist_ok=False)
    unittest.main(argv=[sys.argv[0]], verbosity=2)
