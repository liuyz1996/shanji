"""Check command attribution, pending work, and the bootstrap asset fallback."""

import tempfile
from unittest.mock import patch

from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWebEngineCore import QWebEngineUrlRequestInterceptor

from qa.surface import SurfaceHarness
from shanji.desktop.window import Desktop
from shanji.storage.workspace import Workspace


class DeclineStylesheet(QWebEngineUrlRequestInterceptor):
    missed = False

    def interceptRequest(self, info):
        url = info.requestUrl()
        if url.isLocalFile() and url.toLocalFile().endswith("/workbench.css"):
            self.missed = True
            info.block(True)


class BlockOnce(Desktop):
    def inject(self, ok):
        self.test_interceptor = DeclineStylesheet(self.profile)
        self.profile.setUrlRequestInterceptor(self.test_interceptor)
        super().inject(ok)


class IntegrationSignals(SurfaceHarness):
    def test_degraded_asset_is_not_silently_ignored(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        store = Workspace(folder)
        self.addCleanup(store.close)
        with self.assertLogs("shanji", "INFO") as logs:
            other = BlockOnce(store=store, smoke=True)
            self.addCleanup(other.deleteLater)
            self.addCleanup(other.hide)
            self.assertTrue(QSignalSpy(other.loaded).wait(20000))
            self.assertTrue(other.test_interceptor.missed)
            with patch.object(self, "window", other):
                self.js("click('#sjSwitch')")
                QTest.qWait(530)
                side_by_side = self.js("""
                  return el('#libraryRail').getBoundingClientRect().right <= list.getBoundingClientRect().left &&
                    list.clientHeight>=300;
                """)
        self.assertTrue(side_by_side)
        trace = "\n".join(logs.output)
        self.assertIn("web.style_recovered file=workbench.css", trace)
        self.assertNotIn(folder, trace)

    def test_no_unregistered_sheet_can_be_read(self):
        self.assertFalse(self.window.bridge.recoverStyle("../main.py"))
        self.assertFalse(self.window.bridge.recoverStyle("fake.css"))

    def test_tray_pause_disables_manual_capture(self):
        self.assertTrue(
            self.js("""
          const btn=el('#sjCollect');
          sjDesktop.setCollectionEnabled(false);
          const paused=btn.disabled && btn.title.includes('暂停');
          sjDesktop.setCollectionEnabled(true);
          return paused && !btn.disabled && btn.title==='收取剪贴板';
        """)
        )

    def test_key_and_pointer_submit_each_have_exactly_one_command_event(self):
        for ix, (way, mode) in enumerate(
            [("Enter", 0), ("Ctrl", 1), ("Alt", 2), ("mouse", 0)]
        ):
            with (
                self.subTest(way=way),
                self.assertLogs("shanji.desktop.web", "INFO") as actions,
            ):
                self.window.bridge.activity(
                    "pickP"
                )  # known, payload-free control event
                self.js(f"""
                  sjDesktop.importText('secret-test-{ix}');
                  const way='{way}';
                  const field='#drop .fsearch input';
                  if(way==='mouse')click('#drop [data-to="1"]');
                  else if(way==='Alt'){{
                    click('#drop [data-purpose="2"]');
                    el(field).dispatchEvent(new KeyboardEvent('keydown',{{bubbles:true,cancelable:true,
                      key:'2',code:'Digit2',altKey:true}}));
                  }}else{{
                    input(field,'项目02');
                    el(field).dispatchEvent(new KeyboardEvent('keydown',{{bubbles:true,cancelable:true,
                      key:'Enter',ctrlKey:way==='Ctrl'}}));
                  }}
                """)
                self.assertTrue(self.flush())
                self.assertEqual(len(self.store.data["items"]), ix + 1)
                self.assertEqual(self.store.data["items"][0]["p"], 1)
            text = "\n".join(actions.output)
            self.assertNotIn("secret-test-", text)
            self.assertEqual(text.count("event=import"), 1, text)
            self.assertIn("event=import" + str(mode), text)

    def test_view_receipt_is_not_reported_as_undo(self):
        self.js("sjDesktop.importText('独立收取');click('#drop [data-to=\"1\"]')")
        self.assertTrue(self.flush())
        with self.assertLogs("shanji.desktop.web", "INFO") as actions:
            self.js("click('#toast [data-act=view-saved]')")
            self.assertTrue(self.flush())
        text = "\n".join(actions.output)
        self.assertIn("event=view-saved", text)
        self.assertNotIn("event=undo", text)
