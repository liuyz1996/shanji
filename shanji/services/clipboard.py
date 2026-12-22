"""Take a single user-requested clipboard snapshot. No history or change listeners."""
import base64
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QGuiApplication, QImage, QPixmap

from ..storage.references import COPY_LIMIT, LocalFile, copy_content_ok

MAX_FILES = 100
MAX_EDGE = 8192
MAX_PIXELS = 16_777_216
ENCODED = (("image/png", "png"), ("image/jpeg", "jpg"), ("image/webp", "webp"),
           ("image/bmp", "bmp"), ("image/gif", "gif"))


@dataclass(frozen=True)
class Clip:
    """A snapshot lives in memory only. Suppress bodies and paths in diagnostics."""

    kind: str
    value: object = field(repr=False, default=None)
    skipped: int = 0

    def diagnostic_kind(self):
        """Never pass arbitrary clipboard data or error text to logging."""
        if self.kind in ("image", "files", "text"):
            return self.kind
        if self.kind == "error" and self.value in ("empty", "files", "busy", "large", "textLimit", "invalid"):
            return "error_" + self.value
        return "unknown"


def read_clipboard():
    """GUI thread only. Called exclusively by a deliberate collection action."""
    return snapshot(QGuiApplication.clipboard().mimeData())


def _paths(mime):
    urls = mime.urls()
    local = [Path(url.toLocalFile()) for url in urls if url.isLocalFile() and url.toLocalFile()]
    if not local:
        return None
    return Clip("paths", tuple(local[:MAX_FILES]), len(urls) - min(len(local), MAX_FILES))


def _image(mime):
    for fmt, suffix in ENCODED:
        if not mime.hasFormat(fmt):
            continue
        payload = mime.data(fmt)
        if payload.size() > COPY_LIMIT:
            return Clip("error", "large")
        if payload.size():
            return Clip("encoded", (suffix, bytes(payload)))
    value = mime.imageData()
    if isinstance(value, QPixmap):
        value = value.toImage()
    if not isinstance(value, QImage) or value.isNull():
        return Clip("error", "invalid")
    if (max(value.width(), value.height()) > MAX_EDGE
            or value.width() * value.height() > MAX_PIXELS):
        return Clip("error", "large")
    # Detach from Qt's clipboard before handing work to the encoder thread.
    return Clip("pixels", value.copy())


def snapshot(mime):
    """Prefer a local file reference over a raster fallback for a copied file."""
    if mime is None:
        return Clip("error", "empty")
    if mime.hasUrls():
        paths = _paths(mime)
        if paths:
            return paths
    if mime.hasImage() or any(mime.hasFormat(fmt) for fmt, _ in ENCODED):
        return _image(mime)
    if mime.hasText():
        text = mime.text()
        if len(text) > COPY_LIMIT or len(text.encode("utf-8")) > COPY_LIMIT:
            return Clip("error", "textLimit")
        if text.strip():
            return Clip("text", text.strip())
    return Clip("error", "empty")


def _materialize_files(snapshot_data):
    files = []
    for path in snapshot_data.value:
        try:
            files.append(LocalFile.inspect(path))
        except (ValueError, OSError):
            continue
    if not files:
        return Clip("error", "files")
    return Clip("files", tuple(files), snapshot_data.skipped + len(snapshot_data.value) - len(files))


def _image_packet(suffix, data):
    if len(data) > COPY_LIMIT:
        return Clip("error", "large")
    name = f"剪贴板图片_{datetime.now():%Y%m%d_%H%M%S_%f}.{suffix}"
    if not copy_content_ok(name, data):
        return Clip("error", "invalid")
    mime = next(fmt for fmt, ext in ENCODED if ext == suffix)
    return Clip("image", dict(name=name, mime=mime, data=base64.b64encode(data).decode("ascii")))


def prepare(snapshot_data):
    """Worker thread. Never re-read a newer clipboard or create a file."""
    if snapshot_data.kind == "paths":
        return _materialize_files(snapshot_data)
    if snapshot_data.kind == "encoded":
        return _image_packet(*snapshot_data.value)
    if snapshot_data.kind == "pixels":
        stream = QBuffer()
        if not stream.open(QIODevice.WriteOnly) or not snapshot_data.value.save(stream, "PNG"):
            return Clip("error", "invalid")
        if stream.size() > COPY_LIMIT:
            return Clip("error", "large")
        return _image_packet("png", bytes(stream.data()))
    return snapshot_data
