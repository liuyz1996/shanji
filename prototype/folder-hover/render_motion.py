"""Record an offline folder-hover demo with PySide6, using only its own web view.

No screen capture, input hooks or desktop automation. The trusted local page
draws its own pointer in #film mode. Requires FFmpeg with libx264 in PATH,
--ffmpeg EXE or a local imageio-ffmpeg installation. Usage:

    python render_motion.py --out motion.mp4
"""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

from PySide6.QtCore import QRect, Qt, QUrl
from PySide6.QtGui import QImage
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineSettings
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication


HERE = Path(__file__).resolve().parent
BAND = 4
SEEK = """
(() => {
  try {
    const ok = window.__motionFilm.seek(%s);
    if (ok !== true) return 'seek did not return true';
    void document.body.offsetHeight;
    const images = [...document.images].filter(el => el.getClientRects().length);
    const paint = () => requestAnimationFrame(() => {
      const meter = document.getElementById('sj-render-probe');
      meter.style.background = '%s';
    });
    if (images.some(im => !im.complete)) {
      Promise.all(images.map(im => im.decode().catch(()=>{}))).then(paint);
    } else paint();
    return 'ok';
  } catch (error) { return String(error).slice(0,180); }
})()
"""


def executable(hint):
    if hint:
        return str(hint.resolve(strict=True))
    found = shutil.which("ffmpeg")
    if found:
        return found
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError as err:
        raise RuntimeError("Please supply --ffmpeg or install imageio-ffmpeg") from err


def marker(frame):
    # A distinct color in the bottom margin identifies the painted frame.
    return tuple((frame * k + 31) % 197 + 28 for k in (67, 101, 143))


class DemoPage(QWebEnginePage):
    def __init__(self, profile, owner):
        super().__init__(profile, owner)
        self.errors = []

    def javaScriptConsoleMessage(self, level, message, line, source):
        if level == QWebEnginePage.JavaScriptConsoleMessageLevel.ErrorMessageLevel:
            self.errors.append(f"line {line}: {message[:175]}")


class Studio:
    def __init__(self, width, height):
        self.view = QWebEngineView()
        self.profile = QWebEngineProfile(self.view)
        self.page = DemoPage(self.profile, self.view)
        self.page.settings().setAttribute(QWebEngineSettings.LocalContentCanAccessRemoteUrls, False)
        self.view.setPage(self.page)
        self.view.setAttribute(Qt.WA_ShowWithoutActivating)
        self.view.setWindowFlag(Qt.WindowTransparentForInput, True)
        self.view.setWindowFlag(Qt.Tool, True)
        self.view.setWindowFlag(Qt.WindowDoesNotAcceptFocus, True)
        self.view.setWindowOpacity(0)
        self.view.resize(width, height + BAND)
        self.view.show()
        # Windows may clamp the initial size of a large window at high DPI.
        self.view.setFixedSize(width, height + BAND)
        self.viewport = QRect(0, 0, width, height)

    def close(self):
        self.view.hide()
        self.view.deleteLater()
        QTest.qWait(150)

    def javascript(self, code):
        result = []
        self.page.runJavaScript(code, 0, result.append)
        deadline = time.monotonic() + 8
        while not result and time.monotonic() < deadline:
            QTest.qWait(5)
        if self.page.errors or not result:
            raise RuntimeError(self.page.errors[:4] or "JavaScript timed out")
        return result[0]

    def load(self, file):
        url = QUrl.fromLocalFile(str(file.resolve(strict=True)))
        url.setFragment("film")
        done = QSignalSpy(self.view.loadFinished)
        self.view.load(url)
        if not done.wait(35000) or not done.at(0)[0]:
            raise RuntimeError("Could not load the local demo")
        expected = f"innerWidth === {self.viewport.width()} && innerHeight === {self.viewport.height() + BAND}"
        if not self.javascript(expected):
            raise RuntimeError("Qt changed the viewport size. Try a lower QT_SCALE_FACTOR.")
        self.javascript("""
          document.fonts.ready.then(() => window.__sjFontsPainted=true);
          const meter=document.createElement('div');
          meter.id='sj-render-probe';
          meter.style.cssText='position:fixed;left:0;bottom:0;width:18px;height:4px;'+
              'pointer-events:none;z-index:2147483647;transition:none;animation:none';
          document.body.appendChild(meter);
        """)
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            ms = self.javascript("""
                window.__sjFontsPainted && window.__motionFilm &&
                typeof window.__motionFilm.seek==='function' && window.__motionFilm.duration
            """)
            if ms and math.isfinite(ms) and 0 < ms < 300000:
                return float(ms)
            QTest.qWait(40)
        raise RuntimeError("The #film page must implement __motionFilm.duration and .seek(ms)")

    def paint(self, index, ms):
        rgb = marker(index)
        result = self.javascript(SEEK % (str(ms), "rgb(%d,%d,%d)" % rgb))
        if result != "ok":
            raise RuntimeError(f"Invalid frame {index}: {result}")
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            QTest.qWait(12)
            pixel = self.view.grab(QRect(3, self.viewport.height()+1, 2, 2)).toImage()
            actual = pixel.pixelColor(0, 0).getRgb()[:3]
            if max(abs(a-b) for a,b in zip(rgb,actual)) <= 5:
                frame = self.view.grab(self.viewport).toImage()
                if not frame.isNull():
                    return frame.convertToFormat(QImage.Format_RGBA8888)
        raise RuntimeError(f"Frame {index} was not painted. Expected {rgb}, found {actual}")


def encoder(ffmpeg, args, image, output):
    dims = f"{image.width()}x{image.height()}"
    filters = (f"scale={args.width}:{args.height}:flags=lanczos:out_color_matrix=bt709,"
               "format=yuv420p,setsar=1")
    cmd = [
        ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin", "-n",
        "-f", "rawvideo", "-pixel_format", "rgba", "-video_size", dims,
        "-framerate", str(args.fps), "-i", "pipe:0", "-an", "-vf", filters,
        "-c:v", "libx264", "-threads", "4", "-preset", "medium", "-crf", "15",
        "-g", str(2 * args.fps), "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-movflags", "+faststart", str(output),
    ]
    return subprocess.Popen(cmd, stdin=subprocess.PIPE)


def verify(ffmpeg, movie, count):
    cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-xerror", "-nostdin",
           "-i", str(movie), "-map", "0:v:0", "-progress", "pipe:1", "-f", "null", "-"]
    results = subprocess.run(cmd, check=True, stdout=subprocess.PIPE, text=True).stdout
    decoded = dict(row.split("=", 1) for row in results.splitlines() if "=" in row)
    if decoded.get("progress") != "end" or int(decoded.get("frame", -1)) != count:
        raise RuntimeError(f"Unexpected decoded frame count: {decoded.get('frame')} / {count}")
    print(f"Decoded {count} frames, duration {decoded.get('out_time')}", flush=True)


def record(studio, ffmpeg, args, temp):
    ms = studio.load(args.html)
    count = math.ceil(ms * args.fps / 1000)
    started = time.monotonic()
    first = studio.paint(0, 0)
    print(json.dumps(dict(width=args.width, height=args.height, fps=args.fps,
                          duration_ms=ms, frames=count, scale=studio.view.devicePixelRatioF())),
          flush=True)
    with encoder(ffmpeg, args, first, temp) as process:
        for index in range(count):
            image = studio.paint(index, 1000 * index / args.fps) if index else first
            if image.size() != first.size() or image.bytesPerLine() != 4 * image.width():
                raise RuntimeError("Renderer size or device scale changed")
            process.stdin.write(image.constBits())
            if index and index % (args.fps * 3) == 0:
                print(f"{index}/{count} at {time.monotonic()-started:.1f}s", flush=True)
        process.stdin.close()
        if process.wait() != 0:
            raise RuntimeError("H.264 encoding failed")
    if studio.page.errors:
        raise RuntimeError(studio.page.errors[:4])
    verify(ffmpeg, temp, count)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--html", type=Path, default=HERE/"index.html")
    parser.add_argument("--ffmpeg", type=Path)
    parser.add_argument("--width", type=int, default=1440)
    parser.add_argument("--height", type=int, default=900)
    parser.add_argument("--fps", type=int, choices=[24, 25, 30, 60], default=30)
    args = parser.parse_args()
    if args.out.exists() or args.out.suffix.lower() != ".mp4":
        parser.error("Choose a new MP4 destination")
    if min(args.width, args.height) <= 0 or (args.width%2 or args.height%2):
        parser.error("Both dimensions must be positive and even")
    ffmpeg = executable(args.ffmpeg)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="Shanji-Motion-",dir=args.out.parent) as stage:
        os.environ.update(APPDATA=stage, LOCALAPPDATA=stage)
        application = QApplication([])
        studio = Studio(args.width, args.height)
        temp = Path(stage)/"verified.mp4"
        try:
            record(studio, ffmpeg, args, temp)
            with temp.open("rb") as source, args.out.open("xb") as target:
                shutil.copyfileobj(source, target)
            print("Saved", args.out, args.out.stat().st_size, "bytes")
        finally:
            studio.close()
            application.quit()


if __name__ == "__main__":
    main()
