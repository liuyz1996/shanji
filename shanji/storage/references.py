"""Native file offers and application-only original links, never shortcuts on disk."""
import os
import re
import stat
import uuid
from pathlib import Path

from PySide6.QtGui import QImageReader

from ..file_policy import (
    COPY_LIMIT,
    IMAGES,
    TEXT,
    LocalFile,
    copy_content_ok,
    eligible,
    identity,
    local_info,
)

# Preserve existing import paths, including the QImageReader.read fault-injection seam.
__all__ = (
    "BLOCKED", "COPY_LIMIT", "IMAGES", "MAX_DEPTH", "MAX_FOLDERS", "TEXT",
    "LocalFile", "QImageReader", "References", "StaleOfferError", "check_child_name",
    "copy_content_ok", "eligible", "folder_id", "identity", "list_folders", "local_info",
)

MAX_FOLDERS = 2500
MAX_DEPTH = 12
BLOCKED = (stat.FILE_ATTRIBUTE_REPARSE_POINT | stat.FILE_ATTRIBUTE_OFFLINE |
           stat.FILE_ATTRIBUTE_SYSTEM | stat.FILE_ATTRIBUTE_HIDDEN)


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
        return LocalFile.inspect(file.path, metadata=local_info).identity == file.identity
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
            if LocalFile.inspect(path, metadata=local_info).identity == row[1]:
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
