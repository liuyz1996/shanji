"""Check a trusted local PyInstaller build of Shanji, without starting a normal session."""

import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
TEXT = {".css", ".js", ".md", ".txt", ".svg"}


def check_assets(directory):
    internal = directory / "_internal"
    bundled = internal / "ui"
    if not any(internal.rglob("QtWebEngineProcess.exe")):
        raise RuntimeError("Missing Qt WebEngine process")
    checked = 0
    for src in (ROOT / "ui").rglob("*"):
        if not src.is_file():
            continue
        name = src.relative_to(ROOT / "ui")
        dest = bundled / name
        if src.suffix in TEXT:
            valid = src.read_text(encoding="utf-8") == dest.read_text(encoding="utf-8")
        else:
            valid = src.read_bytes() == dest.read_bytes()
        if not valid:
            raise RuntimeError(f"Different UI asset: {name}")
        checked += 1
    for asset in ("prototype/quickpick/vendor/pinyin-pro.min.js", "prototype/quickpick/search.js"):
        if (ROOT / asset).read_bytes() != (internal / asset).read_bytes():
            raise RuntimeError(f"Different search dependency: {asset}")
    print(f"WebEngine present, {checked} UI files and two search modules match", flush=True)


def check_launch(executable, folder, feature=None):
    env = dict(os.environ, LOCALAPPDATA=str(folder), APPDATA=str(folder))
    env.pop("PYTHONPATH", None)
    result = subprocess.run(
        [str(executable), "--smoke"] + (["--" + feature] if feature else []), cwd=folder, env=env,
        timeout=65, creationflags=subprocess.CREATE_NO_WINDOW, check=False,
    )
    logs = list((folder / "Shanji/logs").glob("smoke_*.log"))
    if result.returncode or len(logs) != 1:
        raise RuntimeError(f"Exit={result.returncode}, isolated logs={len(logs)}")
    text = logs[0].read_text(encoding="utf-8")
    flag = feature + ".smoke" if feature else "smoke.result"
    required = ("mode=smoke", "frozen=True", flag + " passed=True", "app.exit code=0")
    forbidden = ("web.exception", " ERROR ", " CRITICAL ", "web.load_failed", "web.terminated")
    if not all(value in text for value in required) or any(value in text for value in forbidden):
        raise RuntimeError("Unexpected packaged application log")
    if any(folder.rglob("*.sqlite3")):
        raise RuntimeError("Smoke mode created a live database")
    print("Packaged smoke passed, isolated log verified, no workspace database", flush=True)


def check_icon(executable, folder):
    # Use only the executable just built, the project's ICO and a new synthetic link.
    sys.path.insert(0, str(ROOT))
    from shanji.windows.file_icons import icon_png
    from tests.test_file_icons import shortcut

    link = folder / "sample.lnk"
    link.write_bytes(shortcut(target=executable))
    expected = icon_png(ROOT / "ui/shanji.ico")
    if not expected or icon_png(executable) != expected or icon_png(link) != expected:
        raise RuntimeError("The executable or link has a different Windows icon")
    print("Executable and synthetic shortcut match the source icon", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=ROOT / "dist/Shanji")
    directory = parser.parse_args().folder.resolve(strict=True)
    executable = (directory / "Shanji.exe").resolve(strict=True)
    check_assets(directory)
    with tempfile.TemporaryDirectory() as root:
        check_icon(executable, Path(root))
        check_launch(executable, Path(root))
    with tempfile.TemporaryDirectory() as root:
        check_launch(executable, Path(root), "collection")
        print("Isolated file link and restart verified")
    with tempfile.TemporaryDirectory() as root:
        check_launch(executable, Path(root), "media")
        print("Isolated image, pinyin suggestion, thumbnail, confirmation and reopen verified")


if __name__ == "__main__":
    main()
