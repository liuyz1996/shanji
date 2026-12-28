"""Verify the real startup log without loading the desktop or its global hooks."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


_PROBE = """
import sys
from types import SimpleNamespace
import main
from shanji.diagnostics import set_debug, trace_call

@trace_call
def check(value):
    return value

def run(mode, directory):
    check('private-sample-argument')
    set_debug(False)
    check('private-after-toggle')
    return 0

sys.modules['shanji.app'] = SimpleNamespace(run=run)
main.__version__ = sys.argv.pop(1)
raise SystemExit(main.main())
"""


class StartupLogging(unittest.TestCase):
    def startup(self, *flags, version="0.9.2"):
        with tempfile.TemporaryDirectory() as root:
            env = dict(os.environ, LOCALAPPDATA=root, APPDATA=root, TEMP=root, TMP=root)
            subprocess.run(
                [sys.executable, "-B", "-c", _PROBE, version, *flags],
                cwd=Path(__file__).resolve().parents[1], env=env, check=True,
                capture_output=True, timeout=20,
            )
            path, = (Path(root) / "Shanji/logs").glob("*.log")
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("private-", text)
            self.assertNotIn(root, text)
            self.assertIn("app.exit code=0", text)
            return text

    def test_trial_logs_from_start_after_previous_session_switched_off(self):
        for _ in range(2):
            text = self.startup()
            self.assertRegex(text.splitlines()[0], r"app.start .*mode=desktop .*debug=True")
            self.assertEqual(text.count("call.enter"), 1)
            self.assertEqual(text.count("call.exit status=returned"), 1)
            self.assertIn("diagnostics.level detail=False", text)

    def test_explicit_opt_out_wins_even_with_debug(self):
        for flags in [("--no-debug",), ("--debug", "--no-debug"), ("--no-debug", "--debug")]:
            with self.subTest(flags=flags):
                text = self.startup(*flags)
                self.assertIn("debug=False", text.splitlines()[0])
                self.assertNotIn("call.enter", text)

    def test_remediation_trial_defaults_and_local_override(self):
        from shanji import __version__
        self.assertIn("debug=True", self.startup(version=__version__).splitlines()[0])
        self.assertIn("debug=False", self.startup("--no-debug", version=__version__).splitlines()[0])
        for mode in ("--smoke", "--reference"):
            self.assertIn("debug=False", self.startup(mode, version=__version__).splitlines()[0])

    def test_future_releases_and_other_modes_remain_opt_in(self):
        for version, flags in [("0.9.3", ()), ("0.9.2", ("--smoke",)), ("0.9.2", ("--reference",))]:
            with self.subTest(version=version, flags=flags):
                default = self.startup(*flags, version=version)
                self.assertIn("debug=False", default.splitlines()[0])
                self.assertNotIn("call.enter", default)
                verbose = self.startup(*flags, "--debug", version=version)
                self.assertIn("debug=True", verbose.splitlines()[0])
                self.assertIn("call.enter", verbose)
