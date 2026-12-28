"""Read-only attachment inventory for an explicit, offline Shanji backup.

Run python -B -m tools.attachment_report <backup-directory>. No defaults, no
reconciliation writes, and no reads of linked originals or attachment contents.
"""

import argparse
import json
import re
import sqlite3
import stat
import sys
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path


def _plain(path, kind):
    info = path.lstat()
    return (
        kind(info.st_mode)
        and not stat.S_ISLNK(info.st_mode)
        and not (
            getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        )
    )


def _token(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{32}", value) is not None


def _index(folder, owners, entries, issues):
    path = folder / "shanji.sqlite3"
    if not _plain(folder, stat.S_ISDIR) or not _plain(path, stat.S_ISREG):
        raise ValueError("只支持普通文件和目录")
    for suffix in ("-wal", "-shm", "-journal"):
        if Path(str(path) + suffix).exists():
            raise ValueError("备份含未合并的 SQLite 文件")
    uri = path.absolute().as_uri() + "?mode=ro&immutable=1"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA trusted_schema=OFF")
        tables = {
            r[0]
            for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        if "workspace" not in tables:
            raise ValueError("缺少工作区表")
        if "attachment_manifest" in tables:
            for token, name, size, committed in db.execute(
                "SELECT id, name, size, committed FROM attachment_manifest"
            ):
                if _token(token):
                    entries[token] = (name, size, committed)
                else:
                    issues["invalid_manifest"] += 1
        for table, scope in (("workspace", "当前"), ("workspace_recovery", "恢复备份")):
            if table not in tables:
                continue
            for (raw,) in db.execute(f"SELECT body FROM {table}"):
                try:
                    state = json.loads(raw)
                    for key, label in (("items", scope), ("history", scope + "历史")):
                        for card in state[key]:
                            row = card if key == "items" else card.get("value")
                            ref = row.get("attachment") if row else None
                            if _token(ref):
                                owners[ref].add(label)
                            elif ref is not None:
                                issues["invalid_ref"] += 1
                except (
                    ValueError,
                    KeyError,
                    AttributeError,
                    TypeError,
                    RecursionError,
                ):
                    issues["invalid_snapshot"] += 1


def _check(directory, entry):
    try:
        if not _plain(directory, stat.S_ISDIR):
            return "跳过链接或特殊目录"
        names = list(directory.iterdir())
        if any(f.name.casefold() == ".upload-part" for f in names):
            return "存在临时分块"
        candidates = []
        for item in names:
            if not _plain(item, stat.S_ISREG) or item.lstat().st_nlink != 1:
                return "跳过链接或特殊文件"
            candidates.append((item.name, item.lstat().st_size))
        if not candidates:
            return "缺少副本"
        if len(candidates) != 1:
            return "多个候选"
        if entry is None:
            return "旧副本无清单"
        return "名称和长度匹配" if candidates[0] == entry[:2] else "与清单不符"
    except FileNotFoundError:
        return "缺少副本"
    except OSError:
        return "无法核对"


def inspect_copy(folder):
    owners, entries, issues = defaultdict(set), {}, Counter()
    _index(folder, owners, entries, issues)
    files = folder / "attachments"
    tokens = set(owners) | set(entries)
    if files.exists():
        if not _plain(files, stat.S_ISDIR):
            raise ValueError("附件根目录不可为链接")
        for child in files.iterdir():
            if _token(child.name):
                tokens.add(child.name)
            else:
                issues["unrecognized_entry"] += 1
    rows = []
    for token in sorted(tokens):
        entry = entries.get(token)
        state = "无清单" if not entry else ("已提交" if entry[2] == 1 else "未确认")
        rows.append(
            {
                "key": token[:12],
                "sources": sorted(owners[token]),
                "state": state,
                "check": _check(files / token, entry),
            }
        )
    return {"total": len(rows), "warnings": dict(issues), "entries": rows}


def main():
    parser = argparse.ArgumentParser(
        description="只读核对已退出程序的离线备份，不读取原件或副本正文。"
    )
    parser.add_argument("backup", type=Path, help="含 shanji.sqlite3 的离线备份目录")
    args = parser.parse_args()
    try:
        summary = inspect_copy(args.backup)
    except (OSError, ValueError, sqlite3.Error):
        print(
            "无法核对。请确认是完整的离线备份，数据库与附件均为普通文件或目录。",
            file=sys.stderr,
        )
        return 2
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
