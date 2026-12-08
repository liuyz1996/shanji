"""Versioned SQLite workspace and streamed, application-owned attachment copies."""
import base64
import json
import logging
import os
import re
import sqlite3
import uuid
from pathlib import Path

log = logging.getLogger(__name__)


def validate(data):
    if not isinstance(data, dict) or data.get("version") != 1:
        raise ValueError("Unsupported version")
    for field in ("projects", "items", "history", "pinnedIds", "usedIds"):
        if not isinstance(data.get(field), list):
            raise ValueError("Missing list")
    if any(not isinstance(p, str) or not p.strip() for p in data["projects"]):
        raise ValueError("Invalid project")
    count = len(data["projects"])
    for field in ("pinnedIds", "usedIds"):
        values = data[field]
        if any(type(i) is not int or not 0 <= i < count for i in values):
            raise ValueError("Unknown project")
        if len(set(values)) != len(values):
            raise ValueError("Repeated project")
    if len(data["pinnedIds"]) > 3 or data.get("mod") not in ("Alt", "Control", "Shift"):
        raise ValueError("Invalid settings")
    if data.get("project") not in range(-2, count) or data.get("tab") not in range(4):
        raise ValueError("Invalid view")
    ids = set()
    for item in data["items"]:
        if not isinstance(item.get("t"), str) or item.get("p") not in range(-2, count):
            raise ValueError("Invalid card")
        if type(item.get("id")) is not int or item["id"] in ids:
            raise ValueError("Invalid card ID")
        ids.add(item["id"])
    if type(data.get("serial")) is not int or data["serial"] <= max(ids, default=0):
        raise ValueError("Invalid next ID")
    for entry in data["history"]:
        if not isinstance(entry.get("t"), str):
            raise ValueError("Invalid history")


class Workspace:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.files = self.folder / "attachments"
        self.pending = {}
        self.db = sqlite3.connect(self.folder / "shanji.sqlite3", timeout=1)
        with self.db:
            self.db.execute("CREATE TABLE IF NOT EXISTS workspace (id INTEGER PRIMARY KEY, body TEXT NOT NULL)")
        row = self.db.execute("SELECT body FROM workspace WHERE id=1").fetchone()
        self.data = json.loads(row[0]) if row else None
        if self.data is not None:
            validate(self.data)
        log.info("workspace.open existing=%s", self.data is not None)

    def save(self, body):
        data = json.loads(body)
        validate(data)
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO workspace VALUES (1, ?)", (body,))
        self.data = data
        log.info("workspace.commit 本地保存成功 项目=%d 卡片=%d", len(data["projects"]), len(data["items"]))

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
        tmp = dest.parent / ".upload-part"
        if len(encoded) > 1500000:
            raise ValueError("Oversized chunk")
        with tmp.open("ab") as stream:
            stream.write(base64.b64decode(encoded, validate=True))
        if final:
            tmp.replace(dest)
            del self.pending[token]
            log.info("attachment.commit 附件副本保存成功")

    def resolve(self, token):
        if not re.fullmatch("[a-f0-9]{32}", token) or token in self.pending:
            return None
        folder = self.files / token
        if not folder.is_dir() or folder.resolve().parent != self.files.resolve():
            return None
        return next((p for p in folder.iterdir() if p.is_file() and not p.is_symlink()), None)

    def initial(self):
        previews = {}
        if self.data:
            rows = self.data["items"] + [h.get("value") for h in self.data["history"]]
            for row in rows:
                if row and row.get("k") == "img" and (key := row.get("attachment")) and key not in previews:
                    file = self.resolve(key)
                    previews[key] = file.as_uri() if file else ""
        return json.dumps({"data": self.data, "previews": previews})

    def close(self):
        for dest in self.pending.values():
            try:
                (dest.parent / ".upload-part").unlink(missing_ok=True)
                dest.parent.rmdir()
            except OSError:
                log.warning("workspace.partial_cleanup_failed")
        self.pending.clear()
        self.db.close()
