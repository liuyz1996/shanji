"""Generated records on a transparent, input-disabled smoke surface."""
from PySide6.QtTest import QTest

from qa.surface import SurfaceHarness


class LargeLists(SurfaceHarness):
    def setUp(self):
        super().setUp()
        self.js("""
          const d=new Date(), today=[d.getFullYear(),d.getMonth()+1,d.getDate()].join('-');
          items=Array.from({length:6000},(_,i)=>({
            id:i+1,p:0,k:'text',src:'邮件',time:'10:00',t:'QA '+i,
            created:i<2999?today:'2000-1-1',memo:'测试 İ 蓝底 '+i
          }));
          serial=items.length+1;render({filterOnly:true});
        """)

    def test_large_ranges_keep_focus_days_and_match_offsets(self):
        result = self.js("""
          const pages=()=>list.querySelectorAll('.sj-page').length;
          const before=pages();
          reveal(items[2999]);
          const row=el('article[data-id="3000"]');
          const label=row.previousElementSibling.textContent;
          return [before,pages(),label, list.querySelectorAll('article').length];
        """)
        self.assertLess(result[0], 30)
        self.assertLess(result[1], 100)
        self.assertEqual(result[2], '较早收下')
        self.assertLess(result[3], 50)
        self.js("""
          click('#find');input('#search input','蓝底');
          list.querySelector('.sj-page:last-child').focus();
        """)
        for _ in range(80):
            if self.js("return document.activeElement.closest('article')?.dataset.id>5990"):
                break
            QTest.qWait(25)
        self.assertTrue(self.js("""
          const row=document.activeElement.closest('article');
          return +row?.dataset.id>5990 && row.querySelector('mark')?.textContent==='蓝底';
        """))

    def test_same_array_mutations_recompute_filters_counts_and_search(self):
        result = self.js("""
          const total=()=>+el('.sj-title .sj-total').textContent;
          click('#find');input('#search input','蓝底');
          const before=total();
          items[7].p=-2;
          items[30].todo=true;
          items[40].memo='已修改';
          items[50].src='微信';
          origin='邮件';render({filterOnly:true});
          const after=total(), unfiled=el('#inboxEntry .sj-badge').textContent;
          input('#search input','已修改');
          const id=+el('#list article').dataset.id;
          go(1);
          return [before,after,unfiled,id,total()];
        """)
        self.assertEqual(result, [6000, 5996, '1', 41, 1])
