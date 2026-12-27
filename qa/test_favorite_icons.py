"""In-app favorite icons with generated fixtures only. No real desktop hooks."""

from unittest.mock import patch

from PySide6.QtTest import QSignalSpy, QTest

from qa.surface import SurfaceHarness
from shanji.desktop.window import Desktop
from shanji.storage.workspace import Workspace


class FavoriteIcons(SurfaceHarness):
    def setUp(self):
        super().setUp()
        self.js("""
          if (document.body.classList.contains('library-mode')) click('#hide');
          sjFolderStars.load([]);
          projects[0]='宏达 / 门禁';projects[3]='宏达 / 商务';
          syncKeys();selectP(0);go(0);
        """)

    def test_file_switch_and_cancel_keep_original_type(self):
        self.js("""
          add({t:'示例规格.pdf',k:'file',src:'文件',sub:'本地文件 · 1 KB'},0,true);
          go(0);
        """)
        self.assertTrue(
            self.js(
                "return !!el('#list .attachmentIcon[data-suffix=PDF]:not([data-saved])')"
            )
        )
        with self.assertLogs("shanji", "DEBUG") as logs:
            self.js("click('#list [data-act=star]')")
            self.assertTrue(self.flush())
        trace = "\n".join(logs.output)
        self.assertIn("web.control name=fileStar enabled=True", trace)
        self.assertNotIn("示例规格", trace)
        self.assertTrue(
            self.js("""
          const art=el('#list .attachmentIcon');
          return art.dataset.suffix==='PDF' && art.ariaLabel.endsWith('已收藏') &&
            art.querySelectorAll('.sj-ticket').length===1 &&
            getComputedStyle(art.querySelector('.sj-ticket')).backgroundImage.includes('bookmark.svg') &&
            !sjFolderStars.has(0);
        """)
        )
        self.js("go(0);click('#list [data-act=star]')")
        self.assertTrue(self.flush())
        self.assertTrue(
            self.js("""
          return !items[0].star && !el('#list .sj-ticket') && !el('#list .attachmentIcon[data-saved]') &&
            !el('#list .attachmentIcon').ariaLabel.includes('已收藏');
        """)
        )

    def test_editor_preview_is_reversible_and_is_not_a_commit(self):
        self.js("""
          add({t:'测试数据.xlsx',k:'file',src:'文件',sub:'本地文件 · 1 KB'},0,true);
          detail(items[0]);click('#recordStar');
        """)
        self.assertTrue(
            self.js(
                "return !!el('#popup .attachmentIcon .sj-ticket') && !items[0].star"
            )
        )
        self.js("click('#dismiss');click('[data-act=draft-discard]')")
        self.assertTrue(self.js("return !items[0].star && !el('#list .sj-ticket')"))
        self.js("""
          detail(items[0]);click('#recordStar');click('#recordFields [data-purpose="1"]');click('#saveT');
        """)
        self.assertTrue(self.flush())
        self.assertTrue(
            self.js("""
          return items[0].star && items[0].todo &&
            !!el('#list .attachmentIcon.taskIcon[data-kind=sheet] .sj-ticket');
        """)
        )
        self.js("detail(items[0]);click('#recordStar');click('#saveT')")
        self.assertTrue(
            self.js("return items[0].todo && !items[0].star && !el('#list .sj-ticket')")
        )

    def test_thumbnail_and_shortcut_retain_their_content(self):
        self.js("""
          const c=document.createElement('canvas');c.width=80;c.height=44;
          c.getContext('2d').fillRect(4,4,40,10);
          items=[
            {id:1,k:'img',p:0,t:'电路示意',src:'截图',star:true,img:c.toDataURL()},
            {id:2,k:'file',p:0,t:'测试应用.lnk',src:'文件',star:true},
            {id:3,k:'img',p:0,t:'已失效图片',src:'图片',star:true}
          ];
          serial=4;go(0);
        """)
        self.assertTrue(
            self.js("""
          const photo=el('#list .sj-photo-art'), app=el('#list [data-kind=shortcut]');
          return photo?.querySelector('img.photo')?.naturalWidth===80 && photo.ariaLabel==='截图 · 已收藏' &&
            !!photo.querySelector('.sj-ticket') && !!app.querySelector('.shortcutBadge') &&
            !!app.querySelector('.sj-ticket') && !!el('#list [data-kind=image] .sj-ticket');
        """)
        )
        self.assertTrue(
            self.js("""
          detail(items[0]);
          const saved=!!el('.sj-detail-picture .sj-ticket');click('#recordStar');
          return saved && !el('.sj-detail-picture .sj-ticket') && !!el('.sj-detail-picture button');
        """)
        )
        self.js(
            "click('#dismiss');click('[data-act=draft-discard]');items[0].todo=true;go(1)"
        )
        self.assertTrue(
            self.js("return !!el('#list .sj-photo-art[data-saved] .sj-task-thumb')")
        )

    def test_star_from_chooser_does_not_switch_pin_or_change_folder_contents(self):
        with self.assertLogs("shanji", "DEBUG") as logs:
            self.js("""
              add(asText('非收藏内容'),0,true);q.value='正在输入';click('#pickP');
              click('#projectChooser [data-folder-id="3"]');
            """)
            self.assertTrue(self.flush())
        self.assertIn(
            "web.control name=folderStar enabled=True", "\n".join(logs.output)
        )
        self.assertTrue(
            self.js("""
          return project===0 && q.value==='正在输入' && !popup.hidden && !items[0].star &&
            el('[data-folder-id="3"]').ariaPressed==='true' &&
            !!el('#projectChooser [data-to="3"] .sj-ticket');
        """)
        )
        self.assertEqual(self.store.data["pinnedIds"], [0, 1, 2])
        self.assertEqual(self.store.data["folderStars"], [3])
        self.js("q.value='';click('.sj-view-folders')")
        self.assertTrue(
            self.js("""
          return project===-1 && tab===2 && !el('#list #blank') && !el('#list article') &&
            !!el('#list [data-folder-open="3"] .sj-ticket');
        """)
        )
        self.js("click('#list [data-folder-open]')")
        self.assertTrue(
            self.js("return project===3 && tab===0 && !!el('#pickP .sj-ticket')")
        )
        self.js("go(2);click('#list .sj-star-folder')")
        self.assertTrue(
            self.js(
                "return !sjFolderStars.has(3) && !el('#pickP .sj-ticket') && !!el('#blank')"
            )
        )
        self.js("click('#toast button')")
        self.assertTrue(
            self.js("return sjFolderStars.has(3) && !!el('#list [data-folder-open]')")
        )
        self.assertTrue(self.flush())
        self.assertEqual(self.store.data["folderStars"], [3])

    def test_new_project_draft_cannot_be_replaced_by_saved_shortcut(self):
        self.assertTrue(
            self.js("""
          sjFolderStars.load([0]);click('#pickP');
          click('#projectChooser [data-cmd=new]');input('#projectName','新项目草稿');
          const shortcut=el('.sj-view-folders');
          shortcut.click();
          return !popup.hidden && shortcut.getClientRects().length===0 &&
            el('#projectName')?.value==='新项目草稿' && project===0 && projects.length===50;
        """)
        )
        self.assertTrue(
            self.js("""
          click('#backPick');
          return !el('#projectForm') && el('.sj-view-folders').getClientRects().length>0;
        """)
        )
        self.js("click('#dismiss')")

    def test_route_picker_shows_a_marker_without_changing_the_action(self):
        self.assertTrue(
            self.js("""
          sjFolderStars.load([3]);add(asText('选择项目'),0,true);
          detail(items[0]);click('#epPick');
          return !!el('#taskFind [data-to="3"] .sj-ticket') && !el('#taskFind .sj-star-folder') &&
            !el('#popup .sj-view-folders');
        """)
        )
        self.assertTrue(
            self.js("""
          click('#taskFind [data-to="3"]');
          return items[0].p===0 && !!el('#epPick .sj-ticket');
        """)
        )
        self.js("click('#dismiss');click('[data-act=draft-discard]')")

    def test_undo_preserves_order_and_expanded_state(self):
        self.js("sjFolderStars.load([0,1,2,3,4]);selectP(-1);go(2)")
        rows = "return [...list.querySelectorAll('[data-folder-open]')].map(b=>+b.dataset.folderOpen)"
        self.js("""click('#list [data-folder-id="0"]');click('#toast button')""")
        self.assertEqual(self.js(rows), [0, 1, 2])
        self.js(
            """click('#list .sj-more-folders');click('#list [data-folder-id="3"]')"""
        )
        self.assertEqual(self.js(rows), [0, 1, 2, 4])
        self.js("click('#toast button')")
        self.assertEqual(self.js(rows), [0, 1, 2, 3, 4])
        self.assertTrue(self.flush())
        self.assertEqual(self.store.data["folderStars"], [0, 1, 2, 3, 4])

    def test_search_pagination_and_compact_import(self):
        self.js("""click('#pickP');input('#projectChooser .fsearch input','khjf')""")
        self.js(
            """click('#projectChooser [data-folder-id="49"]');input('#projectChooser .fsearch input','')"""
        )
        self.js("""
          for (const id of [0,1,2,3]) click('#projectChooser [data-folder-id="'+id+'"]');
          click('.sj-view-folders');
        """)
        self.assertEqual(
            self.js(
                "return document.querySelectorAll('#list [data-folder-open]').length"
            ),
            3,
        )
        self.js("click('#list .sj-more-folders')")
        self.assertEqual(
            self.js(
                "return document.querySelectorAll('#list [data-folder-open]').length"
            ),
            5,
        )
        self.js("click('#find');input('#search input','宏达商务')")
        self.assertEqual(
            self.js(
                "return [...list.querySelectorAll('[data-folder-open]')].map(b=>+b.dataset.folderOpen)"
            ),
            [3],
        )
        self.js("click('#find');selectP(0);go(0);sjDesktop.importText('仅测试')")
        self.assertTrue(
            self.js("""
          const mark=el('#drop .frow[data-pid="0"] .fpin .sj-ticket');
          return mark?.getBoundingClientRect().width>0 && !el('#drop .sj-star-folder') &&
            getComputedStyle(mark.previousElementSibling).transform==='none';
        """)
        )
        self.js("click('#drop .cancel')")

    def test_restart_with_both_kinds_of_favorites(self):
        self.js("""
          add({t:'演示.docx', k:'file',src:'文件'},0,true);go(0);
          click('#list [data-act=star]');go(0);click('#pickP');
          click('#projectChooser [data-folder-id="0"]');click('#dismiss');
        """)
        self.assertTrue(self.flush())
        reopened = Workspace(self.store.folder)
        self.addCleanup(reopened.close)
        other = Desktop(smoke=True, store=reopened)
        self.addCleanup(other.deleteLater)
        self.addCleanup(other.hide)
        self.assertTrue(QSignalSpy(other.loaded).wait(15000))
        QTest.qWait(250)
        with patch.object(self, "window", other):
            self.assertTrue(
                self.js("""
              selectP(0);go(0);
              return sjFolderStars.has(0) && items[0].star &&
                !!el('#list [data-kind=word] .sj-ticket') && !!el('#pickP .sj-ticket');
            """)
            )
            self.js("click('#sjSwitch')")
            QTest.qWait(450)
            self.assertTrue(
                self.js("return !!el('#libraryRail [data-project=\"0\"] .sj-ticket')")
            )

    def test_narrow_chooser_has_independent_buttons_at_large_text_size(self):
        self.js("""
          projects[0]='宏达科技 / 远程门禁控制器及其安装方案';syncKeys();selectP(0);
          shelf.style.setProperty('--panel-w', '336px');
          shelf.style.setProperty('--panel-h', '320px');
          click('#sjType');click('#panelMenu [data-reading="large"]');
          sjFolderStars.load([0,1,2,3,4,5]);
          click('#pickP');
        """)
        QTest.qWait(320)
        try:
            self.assertTrue(
                self.js("""
              const row=el('#projectChooser [data-pid="0"]');
              const star=row.querySelector('.sj-star-folder');
              const choose=row.querySelector('[data-to]'), pin=row.querySelector('[data-pin]');
              const box=b=>b.getBoundingClientRect();
              const hittable=b=>{
                const r=box(b);
                return b.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));
              };
              return row.scrollWidth<=row.clientWidth+1 && box(star).width>=32 && box(star).height>=32 &&
                box(choose).right<=box(star).left+1 && box(pin).right<=box(choose).left+1 &&
                [star,choose,pin,el('#dismiss'),el('.sj-view-folders')].every(hittable);
            """)
            )
        finally:
            self.js("""
              if(!popup.hidden)click('#dismiss');
              if(menu.hidden)click('#pin');
              click('#panelMenu [data-reading="comfort"]');
            """)

    def test_menu_state_logs_are_bounded(self):
        with self.assertLogs("shanji.desktop.web", "DEBUG") as trace:
            self.window.bridge.controlState("隐私内容不能进入日志", True)
            self.js("click('#pin')")
            self.js("click('#pin')")
            self.js("menu.hidden=true")
            QTest.qWait(60)
        output = "\n".join(trace.output)
        self.assertNotIn("隐私内容", output)
        self.assertEqual(output.count("web.control name=menu enabled=True"), 1)
        self.assertEqual(output.count("web.control name=menu enabled=False"), 1)
