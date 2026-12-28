"""Native file offers and application-only original links, never shortcuts on disk."""
from dataclasses import dataclass
import os
from pathlib import Path
import re
import stat
import uuid

from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QImageReader

from ..windows.file_icons import local_info

COPY_LIMIT = 1_000_000
TEXT = {".txt", ".md", ".csv", ".log", ".json", ".srt", ".tsv"}
IMAGES = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp"}
MAX_FOLDERS = 2500
MAX_DEPTH = 12
BLOCKED = (stat.FILE_ATTRIBUTE_REPARSE_POINT | stat.FILE_ATTRIBUTE_OFFLINE |
           stat.FILE_ATTRIBUTE_SYSTEM | stat.FILE_ATTRIBUTE_HIDDEN)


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


def identity(info):
    return f"{info.st_dev}:{info.st_ino}"


@dataclass(frozen=True, repr=False)
class LocalFile:
    path: Path
    size: int
    identity: str
    modified: int

    @classmethod
    def inspect(cls, path):
        path = Path(path)
        info = local_info(path)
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


def folder_id(path):
    info = local_info(path)
    if not info or not stat.S_ISDIR(info.st_mode):
        raise ValueError("Not a supported local directory")
    return identity(info)


def list_folders(roots, limit=MAX_FOLDERS):
    """Breadth-first traversal of explicitly chosen roots. Never read file contents."""
    queue = [(p, marker, 0) for p, marker in roots]
    found, seen = [], set()
    incomplete = False
    for path, marker, depth in queue:
        if path in seen:
            continue
        if len(found) >= limit:
            incomplete = True
            break
        seen.add(path)
        try:
            # On Windows DirEntry.stat() may return zero volume and file IDs.
            current = folder_id(path)
            if marker is not None and current != marker:
                incomplete = True
                continue
            found.append((path, current))
            if depth >= MAX_DEPTH:
                incomplete = True
                continue
            with os.scandir(path) as entries:
                for entry in entries:
                    if len(queue) >= 2 * limit:
                        incomplete = True
                        break
                    if not entry.is_dir(follow_symlinks=False):
                        continue
                    info = entry.stat(follow_symlinks=False)
                    if not info.st_file_attributes & BLOCKED:
                        queue.append((Path(entry.path), None, depth + 1))
        except (OSError, ValueError):
            incomplete = True
    return found, incomplete


def check_child_name(name):
    if (not name or len(name) > 100 or name.strip() != name or name.endswith(".")
            or name in (".", "..") or os.path.isreserved(name)
            or any(char in name for char in '/\\:%\x00')):
        raise ValueError("Invalid folder name")


class StaleOfferError(ValueError):
    """Only the original offer IDs cross the bridge, never source paths."""

    def __init__(self, tokens):
        super().__init__("File identity changed before confirmation")
        self.tokens = sorted(tokens)


def _linked_ids(db, tokens):
    """One query per bounded group, including duplicate history references."""
    keys = tuple(tokens)
    found = set()
    for start in range(0, len(keys), 500):
        batch = keys[start:start + 500]
        params = ",".join("?" for _ in batch)
        found.update(row[0] for row in db.execute(
            f"SELECT id FROM file_links WHERE id IN ({params})", batch))
    return found


def _linked_rows(data):
    for row in data["items"]:
        if "sourceRef" in row:
            yield row
    for entry in data["history"]:
        row = entry.get("value")
        if row and "sourceRef" in row:
            yield row


def _same_file(file):
    """Allow editing an existing original, but never follow a replacement."""
    try:
        return LocalFile.inspect(file.path).identity == file.identity
    except (ValueError, OSError):
        return False


class References:
    """File offers only enter SQLite with the snapshot that confirms them."""
    def __init__(self, db):
        self.db = db
        self.pending = {}
        self.folders = {}
        with db:
            db.execute("CREATE TABLE IF NOT EXISTS file_links "
                       "(id TEXT PRIMARY KEY, path TEXT NOT NULL, identity TEXT NOT NULL)")
            db.execute("CREATE INDEX IF NOT EXISTS file_link_lookup ON file_links(identity,path)")
            db.execute("CREATE TABLE IF NOT EXISTS search_roots "
                       "(id TEXT PRIMARY KEY, path TEXT NOT NULL, identity TEXT NOT NULL)")

    def offer(self, file):
        key = uuid.uuid4().hex
        # Do not expose a source path to the renderer or reuse an active offer.
        # A different file with the same name (even at a replaced path) is distinct.
        related = [row[0] for row in self.db.execute(
            "SELECT id FROM file_links WHERE identity=? AND path=?", (file.identity, str(file.path)))]
        related.extend(k for k, other in self.pending.items() if file == other)
        self.pending[key] = file
        return dict(ref=key, name=file.path.name, parentLabel=file.path.parent.name, size=file.size,
                    canCopy=eligible(file.path.name, file.size), related=related)

    def recover(self, data):
        """Keep the card and existing copy if only the original link is broken."""
        rows = list(_linked_rows(data))
        keys = {r["sourceRef"] for r in rows
                if isinstance(r["sourceRef"], str) and re.fullmatch(r"[0-9a-f]{32}", r["sourceRef"])}
        found = _linked_ids(self.db, keys)
        repairs = 0
        for item in rows:
            key = item["sourceRef"]
            if not isinstance(key, str) or key not in found:
                del item["sourceRef"]
                item["sub"] = "原件关联缺失"
                repairs += 1
        return repairs

    def verify_offers(self, tokens):
        invalid = {key for key in tokens if key not in self.pending or not _same_file(self.pending[key])}
        if invalid:
            raise StaleOfferError(invalid)

    def commit(self, data):
        refs = set()
        for item in _linked_rows(data):
            token = item["sourceRef"]
            if not isinstance(token, str) or not re.fullmatch(r"[0-9a-f]{32}", token):
                raise ValueError("Invalid file ID")
            refs.add(token)
        old = refs.difference(self.pending)
        if old != _linked_ids(self.db, old):
            raise ValueError("Unknown file ID")
        fresh = refs - old
        self.verify_offers(fresh)
        if fresh:
            self.db.executemany("INSERT INTO file_links VALUES(?,?,?)",
                                ((key, str(self.pending[key].path), self.pending[key].identity)
                                 for key in fresh))
        return fresh

    def source(self, token):
        row = self.db.execute("SELECT path,identity FROM file_links WHERE id=?", (token,)).fetchone()
        if not row:
            return None
        path = Path(row[0])
        try:
            if LocalFile.inspect(path).identity == row[1]:
                return path
        except (OSError, ValueError):
            pass
        return None

    def add_root(self, path):
        tag = folder_id(path)
        with self.db:
            self.db.execute("DELETE FROM search_roots WHERE path=? COLLATE NOCASE", (str(path),))
            key = uuid.uuid4().hex
            self.db.execute("INSERT INTO search_roots VALUES (?,?,?)", (key, str(path), tag))
        return key

    def roots(self):
        return {key: (Path(path), tag) for key, path, tag in self.db.execute(
            "SELECT id,path,identity FROM search_roots ORDER BY rowid DESC")}

    def forget_root(self, token):
        with self.db:
            self.db.execute("DELETE FROM search_roots WHERE id=?", (token,))
        self.folders.clear()

    def directory(self, path, tag):
        key = uuid.uuid5(uuid.NAMESPACE_URL, str(path) + "#" + tag).hex
        self.folders[key] = (path, tag)
        return dict(id=key, name=path.name, path=str(path))

    def choose(self, key, child=None):
        path, tag = self.folders[key]
        if folder_id(path) != tag:
            raise ValueError("Directory changed")
        if child is not None:
            check_child_name(child)
            path = path / child
            if len(str(path)) >= 260:
                raise ValueError("Directory name too long")
            path.mkdir(exist_ok=False)
            tag = folder_id(path)
        return self.directory(path, tag)
