"""Versioned SQLite workspace and streamed, application-owned attachment copies."""
import base64
import json
import logging
import os
import re
import sqlite3
import stat
import uuid
from pathlib import Path
from time import monotonic

from ..diagnostics import trace_call
from .references import References
from ..windows.press import KEYS, MODES

log = logging.getLogger(__name__)
PART_FILE = ".upload-part"


def valid_token(token):
    return isinstance(token, str) and re.fullmatch("[a-f0-9]{32}", token) is not None


@trace_call
def validate(data, *, recover=False):
    """Reject malformed data, or repair known legacy fields in a private load copy."""
    if not isinstance(data, dict) or data.get("version") != 1:
        raise ValueError("Unsupported version")
    for field in ("projects", "items", "history", "pinnedIds", "usedIds"):
        if not isinstance(data.get(field), list):
            raise ValueError("Missing list")
    count = len(data["projects"])
    _validate_projects(data, count)
    _validate_cards(data, count)
    repairs = _validate_history_and_attachments(data, recover)
    return repairs + _validate_folder_refs(data, count, recover) + _validate_folder_stars(data, count, recover)


def _validate_folder_stars(data, count, recover):
    """Optional project IDs are independent of the ordered three-pin list."""
    raw = data.get("folderStars", [])
    cleaned = list(dict.fromkeys(
        uid for uid in raw if type(uid) is int and 0 <= uid < count
    )) if isinstance(raw, list) else []
    if isinstance(raw, list) and len(raw) == len(cleaned):
        return 0
    if not recover:
        raise ValueError("Invalid folder favorite list")
    data["folderStars"] = cleaned
    return 1


def _folder_entry_valid(key, entry, count):
    return (isinstance(key, str) and key.isascii() and key.isdecimal()
            and len(key) <= 10 and str(int(key)) == key and int(key) < count
            and isinstance(entry, dict) and valid_token(entry.get("id"))
            and isinstance(entry.get("name"), str) and bool(entry["name"].strip())
            and isinstance(entry.get("path"), str) and Path(entry["path"]).name == entry["name"]
            and bool(re.fullmatch(r"[A-Za-z]:\\", Path(entry["path"]).anchor))
            and ".." not in Path(entry["path"]).parts)


def _validate_folder_refs(data, count, recover):
    entries = data.get("folderRefs", {})
    if not isinstance(entries, dict):
        if not recover:
            raise ValueError("Invalid folder references")
        data["folderRefs"] = {}
        return 1
    bad = [key for key, value in entries.items() if not _folder_entry_valid(key, value, count)]
    if bad and not recover:
        raise ValueError("Invalid folder entry")
    for key in bad:
        del entries[key]
    return len(bad)


def _validate_projects(data, count):
    if any(not isinstance(p, str) or not p.strip() for p in data["projects"]):
        raise ValueError("Invalid project")
    for field in ("pinnedIds", "usedIds"):
        values = data[field]
        if any(type(i) is not int or not 0 <= i < count for i in values):
            raise ValueError("Unknown project")
        if len(set(values)) != len(values):
            raise ValueError("Repeated project")
    name = data.get("collectionKey", data.get("mod"))
    if (len(data["pinnedIds"]) > 3 or data.get("mod") not in ("Alt", "Control", "Shift")
            or not isinstance(name, str) or name not in KEYS
            or data.get("captureMode", "double") not in MODES):
        raise ValueError("Invalid settings")
    if data.get("project") not in range(-2, count) or data.get("tab") not in range(4):
        raise ValueError("Invalid view")


def _validate_cards(data, count):
    ids = set()
    for item in data["items"]:
        if (not isinstance(item, dict) or not isinstance(item.get("t"), str)
                or item.get("p") not in range(-2, count)):
            raise ValueError("Invalid card")
        if type(item.get("id")) is not int or item["id"] in ids:
            raise ValueError("Invalid card ID")
        ids.add(item["id"])
    if type(data.get("serial")) is not int or data["serial"] <= max(ids, default=0):
        raise ValueError("Invalid next ID")


def _validate_history_and_attachments(data, recover):
    """Only repair snapshot and token fields after all required fields pass."""
    repairs = 0
    cards = list(data["items"])
    for entry in data["history"]:
        if not isinstance(entry, dict) or not isinstance(entry.get("t"), str):
            raise ValueError("Invalid history")
        snapshot = entry.get("value")
        if snapshot is None:
            continue
        if isinstance(snapshot, dict) and isinstance(snapshot.get("t"), str):
            cards.append(snapshot)
        elif recover:
            # The UI can use the history title if the captured card is unreadable.
            entry["value"] = None
            repairs += 1
        else:
            raise ValueError("Invalid history snapshot")
    for card in cards:
        token = card.get("attachment")
        if token is not None and not valid_token(token):
            if not recover:
                raise ValueError("Invalid attachment reference")
            del card["attachment"]
            repairs += 1
    return repairs


class Workspace:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.files = self.folder / "attachments"
        self.pending = {}
        self.db = sqlite3.connect(self.folder / "shanji.sqlite3", timeout=1)
        with self.db:
            self.db.execute("CREATE TABLE IF NOT EXISTS workspace (id INTEGER PRIMARY KEY, body TEXT NOT NULL)")
        try:
            self.references = References(self.db)
            self.data = self._load()
        except Exception:
            self.db.close()
            raise
        log.info("workspace.open existing=%s", self.data is not None)

    @trace_call
    def _load(self):
        while row := self.db.execute("SELECT body FROM workspace WHERE id=1").fetchone():
            original = row[0]
            data = json.loads(original)
            repairs = validate(data, recover=True)
            repairs += self.references.recover(data)
            if not repairs:
                return data

            with self.db:
                changed = self.db.execute(
                    "UPDATE workspace SET body=? WHERE id=1 AND body=?",
                    (json.dumps(data), original),
                )
                if not changed.rowcount:
                    continue  # A concurrent writer won. Re-read its committed state.
                self.db.execute("CREATE TABLE IF NOT EXISTS workspace_recovery ("
                                "id INTEGER PRIMARY KEY, recovered_at TEXT DEFAULT CURRENT_TIMESTAMP, "
                                "body TEXT NOT NULL)")
                self.db.execute("INSERT INTO workspace_recovery (body) VALUES (?)", (original,))
            log.warning("workspace.recovered 已保留修复前工作区 修复字段数=%d", repairs)
            return data
        return None

    @trace_call
    def save(self, body):
        started = monotonic()
        stage = "decode"
        try:
            data = json.loads(body)
            stage = "validate"
            validate(data)
            stage = "sqlite"
            writing = monotonic()
            with self.db:
                links = self.references.commit(data)
                self.db.execute("INSERT OR REPLACE INTO workspace VALUES (1, ?)", (body,))
            committed = monotonic()
            for token in links:
                self.references.pending.pop(token, None)
        except Exception:
            # The bridge logs the sanitized exception. Report only the stage here.
            log.warning("workspace.stage_failed stage=%s elapsed_ms=%.2f",
                        stage, (monotonic() - started) * 1000)
            raise
        self.data = data
        if log.isEnabledFor(logging.DEBUG):
            marked = sum(bool(card.get("star")) for card in data["items"] if card.get("k") in ("file", "img"))
            log.debug("workspace.favorites file_items=%d folders=%d", marked, len(data.get("folderStars", [])))
        log.info("workspace.commit 本地保存成功 项目=%d 卡片=%d check_ms=%.2f sql_ms=%.2f",
                 len(data["projects"]), len(data["items"]), (writing - started) * 1000,
                 (committed - writing) * 1000)

    @trace_call
    def start_file(self, name):
        safe = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(" .")[:150].rstrip(" .")
        if not safe or os.path.isreserved(safe):
            safe = "attachment_" + safe
        token = uuid.uuid4().hex
        folder = self.files / token
        folder.mkdir(parents=True)
        self.pending[token] = folder / safe
        return token

    def append(self, token, encoded, final):
        dest = self.pending[token]
        tmp = dest.parent / PART_FILE
        if len(encoded) > 1500000:
            raise ValueError("Oversized chunk")
        with tmp.open("ab") as stream:
            stream.write(base64.b64decode(encoded, validate=True))
        if final:
            tmp.replace(dest)
            del self.pending[token]
            log.info("attachment.commit 附件副本保存成功")

    def resolve(self, token):
        if not valid_token(token) or token in self.pending:
            return None
        folder = self.files / token
        try:
            # Check the directory and each entry without following shortcuts,
            # junctions or symlinks, including when an attachment was replaced.
            for directory in (self.files, folder):
                info = directory.lstat()
                if not stat.S_ISDIR(info.st_mode) or info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                    return None
            for path in folder.iterdir():
                info = path.lstat()
                if (path.name.casefold() != PART_FILE and stat.S_ISREG(info.st_mode)
                        and not info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT
                        and info.st_nlink == 1):
                    return path
        except OSError:
            return None
        return None

    @trace_call
    def initial(self):
        previews = {}
        if self.data:
            rows = self.data["items"] + [h.get("value") for h in self.data["history"]]
            for row in rows:
                if not row or row.get("k") != "img":
                    continue
                key = row.get("attachment")
                if isinstance(key, str) and key and key not in previews:
                    file = self.resolve(key)
                    previews[key] = file.as_uri() if file else ""
        return json.dumps({"data": self.data, "previews": previews})

    @trace_call
    def abort(self, token):
        """Release only this session's unfinished copy. Committed tokens are inert."""
        dest = self.pending.pop(token, None)
        if dest is None:
            return
        try:
            (dest.parent / PART_FILE).unlink(missing_ok=True)
            dest.parent.rmdir()
        except OSError:
            log.warning("workspace.partial_cleanup_failed")

    def close(self):
        pending = len(self.pending)
        for token in list(self.pending):
            self.abort(token)
        self.db.close()
        log.info("workspace.closed pending_at_exit=%d", pending)
