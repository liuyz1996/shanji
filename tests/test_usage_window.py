"""Controlled process counters for SJ-008. Never enumerate external applications."""

import logging
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from shanji.desktop.health import UsageWindow


class UsageTelemetry(TestCase):
    def setUp(self):
        self.window = SimpleNamespace(
            isVisible=Mock(return_value=True),
            importing=False,
            dock=SimpleNamespace(mode="floating"),
            bridge=SimpleNamespace(last_activity=10),
            view=SimpleNamespace(paint_count=2),
            storage=SimpleNamespace(writer=SimpleNamespace(active=None)),
        )
        self.sample = UsageWindow(self.window)
        self.sample.cpus = 4

    def test_only_metadata_for_one_steady_state(self):
        with (
            self.assertLogs("shanji.desktop.health", "DEBUG") as records,
            patch("shanji.desktop.health.process_time", side_effect=[40, 88]),
        ):
            self.sample.sample(0)
            self.window.view.paint_count += 8
            for tick in range(1, 61):
                self.sample.sample(tick)
        self.assertEqual(len(records.output), 1)
        self.assertIn("mode=floating", records.output[0])
        self.assertIn(
            "machine_pct=20.00 paints=8 command_changed=False", records.output[0]
        )
        self.assertNotIn("last_activity", records.output[0])

    def test_mode_change_sleep_and_opt_out_reset_interval(self):
        with self.assertNoLogs("shanji.desktop.health", "INFO"):
            self.sample.sample(0)
            self.assertIsNone(self.sample.started)
        with self.assertLogs("shanji.desktop.health", logging.DEBUG) as captured:
            self.sample.sample(1)
            self.sample.sample(70)
            self.window.dock.mode = "library"
            for i in range(71, 100):
                self.sample.sample(i)
            self.window.isVisible.return_value = False
            for i in range(100, 161):
                if i == 114:
                    self.window.bridge.last_activity += 1
                    self.window.storage.writer.active = 3
                self.sample.sample(i)
        self.assertEqual(len(captured.output), 1)
        self.assertIn("mode=hidden", captured.output[0])
        self.assertIn("command_changed=True writer_observed=True", captured.output[0])
