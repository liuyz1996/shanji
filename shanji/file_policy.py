"""Shared original-file identity and small-copy policy."""
import os
import re
import stat
from dataclasses import dataclass
from pathlib import Path

COPY_LIMIT = 1_000_000
TEXT = {".txt", ".md", ".csv", ".log", ".json", ".srt", ".tsv"}
IMAGES = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp"}


def eligible(name, size):
    return 0 <= size <= COPY_LIMIT and Path(name).suffix.casefold() in TEXT | IMAGES


_MAX_EDGE = 8192
_MAX_PIXELS = 4096 * 4096
_MAX_FRAMES = 64
_BINARY_CONTROLS = re.compile(r"[\x00-\x08\x0b\x0e-\x1f\x7f-\x9f]")


def _image_envelope(suffix, data):
    """Reject truncated streams even if a tolerant decoder renders part of them."""
    if suffix == ".png":
        return data.startswith(b"\x89PNG\r\n\x1a\n") and data.endswith(b"IEND\xaeB\x60\x82")
    if suffix in (".jpg", ".jpeg"):
        return data.startswith(b"\xff\xd8\xff") and data.endswith(b"\xff\xd9")
    if suffix == ".gif":
        return data.startswith((b"GIF87a", b"GIF89a")) and data.endswith(b";")
    if suffix == ".bmp":
        return data.startswith(b"BM") and int.from_bytes(data[2:6], "little") == len(data)
    return (suffix == ".webp" and data.startswith(b"RIFF") and data[8:12] == b"WEBP"
            and int.from_bytes(data[4:8], "little") + 8 == len(data))


def _image_ok(suffix, data):
    from PySide6.QtCore import QBuffer, QIODevice
    from PySide6.QtGui import QImageReader

    if not _image_envelope(suffix, data):
        return False
    stream = QBuffer()
    stream.setData(data)
    if not stream.open(QIODevice.ReadOnly):
        return False
    fmt = b"jpeg" if suffix == ".jpg" else suffix[1:].encode("ascii")
    reader = QImageReader(stream, fmt)
    reader.setAutoDetectImageFormat(False)
    if not reader.canRead():
        return False
    size = reader.size()
    if size.isEmpty() or max(size.width(), size.height()) > _MAX_EDGE:
        return False
    count = reader.imageCount()
    if not 1 <= count <= _MAX_FRAMES or size.width() * size.height() * count > _MAX_PIXELS:
        return False
    # No global Qt settings. A failed decode returns a null image of size 0 × 0.
    return all(reader.read().size() == size for _ in range(count))


def _text_ok(data):
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        encodings = ("utf-16",)
    elif data.startswith(b"\xef\xbb\xbf"):
        encodings = ("utf-8-sig",)
    else:
        encodings = ("utf-8", "gb18030")
    for encoding in encodings:
        try:
            value = data.decode(encoding)
        except UnicodeDecodeError:
            continue
        return not value.lstrip().startswith("%PDF-") and not _BINARY_CONTROLS.search(value)
    return False


def copy_content_ok(name, data):
    """Validate small copies only. Originals outside this policy remain linkable."""
    if not eligible(name, len(data)):
        return False
    suffix = Path(name).suffix.casefold()
    if suffix in IMAGES:
        return _image_ok(suffix, data)
    if data.startswith((b"PK\x03\x04", b"\xd0\xcf\x11\xe0", b"\x7fELF", b"MZ\x90")):
        return False
    return _text_ok(data)


def local_info(path):
    """Load the fixed-volume check only when inspecting an actual local path."""
    from .local_metadata import local_info as inspect_path

    return inspect_path(path)


def identity(info):
    return f"{info.st_dev}:{info.st_ino}"


class FolderSelected(ValueError):
    """A plain local directory, intentionally excluded from attachment intake."""


@dataclass(frozen=True, repr=False)
class LocalFile:
    path: Path
    size: int
    identity: str
    modified: int

    @classmethod
    def inspect(cls, path, *, metadata=local_info):
        path = Path(path)
        info = metadata(path)
        if info and stat.S_ISDIR(info.st_mode):
            raise FolderSelected("Folder cannot be imported as a file")
        if not info or not stat.S_ISREG(info.st_mode):
            raise ValueError("Unsupported local file")
        return cls(path, info.st_size, identity(info), info.st_mtime_ns)

    def read_small(self):
        if not eligible(self.path.name, self.size) or LocalFile.inspect(self.path) != self:
            raise ValueError("File changed or exceeds policy")
        with self.path.open("rb") as stream:
            info = os.fstat(stream.fileno())
            if identity(info) != self.identity or info.st_size != self.size:
                raise ValueError("Changed source")
            data = stream.read(COPY_LIMIT + 1)
        if (len(data) != self.size or LocalFile.inspect(self.path) != self
                or not copy_content_ok(self.path.name, data)):
            raise ValueError("Invalid small attachment")
        return data


def inspect_candidates(paths, cancelled=None):
    """Return ordered offers and separate, non-identifying exclusion counts."""
    accepted, omitted = [], {}
    for path in paths:
        if cancelled is not None and cancelled.is_set():
            break
        try:
            accepted.append(LocalFile.inspect(path))
        except (ValueError, OSError) as error:
            if isinstance(error, FolderSelected):
                reason = "folders"
            elif isinstance(error, OSError):
                reason = "unavailable"
            else:
                reason = "unsupported"
        else:
            continue
        omitted[reason] = omitted.get(reason, 0) + 1
    return accepted, omitted
