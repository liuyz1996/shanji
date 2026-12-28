"""Staged application copies. Never remove a file during reconciliation."""
from functools import partial
import json
import logging
import os
from pathlib import Path
import re
import stat

from .sqlite_wait import bounded_wait

log = logging.getLogger(__name__)
PART_FILE = ".upload-part"


def safe_name(folder, name):
    """Keep the final extension and respect the Windows UTF-16 path budget."""
    clean = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(" .")
    suffix = Path(clean).suffix
    stem = clean.removesuffix(suffix)
    budget = min(150, 258 - len(str(folder).encode("utf-16-le")) // 2)
    room = budget - len(suffix.encode("utf-16-le")) // 2
    if room < 1 or budget < len(PART_FILE):
        raise ValueError("Attachment path too long")
    stem = stem.encode("utf-16-le")[:room * 2].decode("utf-16-le", errors="ignore").rstrip(" .")
    if not stem or os.path.isreserved(stem + suffix):
        stem = "attachment"[:room]
    return stem + suffix


def _plain_directory(path):
    info = path.lstat()
    return stat.S_ISDIR(info.st_mode) and not info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT


def _candidate(path, expected):
    if path.name.casefold() == PART_FILE or (expected and path.name != expected[0]):
        return False
    info = path.lstat()
    return (stat.S_ISREG(info.st_mode) and info.st_nlink == 1
            and not info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT
            and (not expected or info.st_size == expected[1]))


def _matching_tokens(data, pending):
    if not isinstance(data, dict):
        return set()
    items, history = data.get("items"), data.get("history")
    rows = list(items) if isinstance(items, list) else []
    if isinstance(history, list):
        rows.extend(entry.get("value") for entry in history if isinstance(entry, dict))
    return {row["attachment"] for row in rows if isinstance(row, dict)
            and isinstance(row.get("attachment"), str) and row["attachment"] in pending}


class AttachmentIndex:
    def __init__(self, db, files):
        self.db = db
        self.files = files
        with db:
            db.execute("CREATE TABLE IF NOT EXISTS attachment_manifest ("
                       "id TEXT PRIMARY KEY, name TEXT NOT NULL, size INTEGER NOT NULL, "
                       "committed INTEGER NOT NULL DEFAULT 0)")
            db.execute("CREATE INDEX IF NOT EXISTS staged_copies ON attachment_manifest(id) "
                       "WHERE committed=0")

    def stage(self, token, dest, tmp):
        # Durable before rename. An interrupted transfer remains discoverable.
        with self.db:
            self.db.execute("INSERT INTO attachment_manifest(id,name,size) VALUES (?,?,?)",
                            (token, dest.name, tmp.stat().st_size))

    def _pending(self):
        return {key for key, in self.db.execute("SELECT id FROM attachment_manifest WHERE committed=0")}

    def _register(self, keys):
        if keys:
            self.db.executemany("UPDATE attachment_manifest SET committed=1 WHERE id=?",
                                ((key,) for key in keys))

    def commit(self, data):
        """Participate in the caller's snapshot transaction, including history-only references."""
        pending = self._pending()
        if pending:
            self._register(_matching_tokens(data, pending))

    def reconcile(self, data):
        pending = self._pending()
        if not pending:
            return
        linked = _matching_tokens(data, pending)
        if pending - linked and self.db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='workspace_recovery'").fetchone():
            for body, in self.db.execute("SELECT body FROM workspace_recovery"):
                try:
                    linked.update(_matching_tokens(json.loads(body), pending))
                except (TypeError, ValueError, RecursionError):
                    log.warning("attachment.unreadable_backup")
        with self.db:
            self._register(linked)
        if pending - linked:
            log.warning("attachment.recovery_needed count=%d", len(pending - linked))

    def uncommitted_count(self):
        return self.db.execute("SELECT count(*) FROM attachment_manifest WHERE committed=0").fetchone()[0]

    def manifest(self):
        return {key: (name, size) for key, name, size in self.db.execute(
            "SELECT id,name,size FROM attachment_manifest")}

    def resolver(self, token, manifest=None):
        """Snapshot a single indexed row here. Only filesystem checks may run off-thread."""
        if manifest is None:
            # An optional icon must not stall navigation behind an exclusive writer.
            with bounded_wait(self.db, 0):
                expected = self.db.execute("SELECT name,size FROM attachment_manifest WHERE id=?",
                                           (token,)).fetchone()
        else:
            expected = manifest.get(token)
        return partial(_resolve_file, self.files, token, expected)

    def resolve(self, token, manifest=None):
        return self.resolver(token, manifest)()


def _resolve_file(files, token, expected):
    folder = files / token
    try:
        if not _plain_directory(files) or not _plain_directory(folder):
            return None
        found = None
        for path in folder.iterdir():
            if _candidate(path, expected):
                if found is not None:
                    log.warning("attachment.ambiguous_legacy_copy")
                    return None
                found = path
        return found
    except OSError:
        return None
