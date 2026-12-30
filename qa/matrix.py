"""Run synthetic Windows flow checks in four fresh Qt processes, without changing Windows."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCALES = (1.0, 1.25, 1.5, 2.0)
SUITES = (
    "qa.test_collection", "qa.test_manual_picker", "qa.test_usability", "qa.test_batch_review", "qa.test_discovery", "qa.test_dates",
    "qa.test_flow_edges", "qa.test_shortcut_drop", "qa.test_picker_dismiss",
    "qa.test_typography", "qa.test_icons", "qa.test_live_resize", "qa.test_resize",
    "qa.test_ui31_art", "qa.test_ui31_picker", "qa.test_ui31_receipts",
    "qa.test_ui31_search", "qa.test_ui31_destination", "qa.test_ui31_preferences", "qa.test_ui31_tray",
)


def worker(target):
    from qa.surface import app

    actual = app.primaryScreen().devicePixelRatio()
    if target == "baseline":
        print(actual)
        return 0
    print(f"Requested {target} / measured {actual}", flush=True)
    if abs(actual - float(target)) > 0.001:
        print("Scale unavailable on this host")
        return 2
    suite = unittest.defaultTestLoader.loadTestsFromNames(SUITES)
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    return int(not result.wasSuccessful() or bool(result.skipped))


def main():
    if len(sys.argv) > 1:
        return worker(sys.argv[1])
    env = dict(os.environ, PYTHONUTF8="1", QT_SCALE_FACTOR_ROUNDING_POLICY="PassThrough")
    env.pop("QT_SCALE_FACTOR", None)
    command = [sys.executable, "-m", "qa.matrix"]
    with tempfile.TemporaryDirectory() as folder:
        env["LOCALAPPDATA"] = folder
        base = float(subprocess.check_output(command + ["baseline"], cwd=ROOT, env=env, text=True))
        failed = []
        for target in SCALES:
            env["QT_SCALE_FACTOR"] = str(target / base)
            env["LOCALAPPDATA"] = str(Path(folder) / str(target))
            result = subprocess.run(command + [str(target)], cwd=ROOT, env=env, check=False)
            if result.returncode:
                failed.append(target)
    print("Failed scales:", failed, flush=True)
    return int(bool(failed))


if __name__ == "__main__":
    raise SystemExit(main())
