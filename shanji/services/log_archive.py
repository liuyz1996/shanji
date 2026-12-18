"""Read-only session index for the files created by diagnostics.configure."""
from datetime import datetime, timedelta
from heapq import nlargest
import os
from pathlib import Path
import re
import stat

from .log_titles import log_title


_NAME = re.compile(
    r"(?P<base>(?P<kind>shanji|smoke|reference)_"
    r"(?P<stamp>[0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9]{2}-[0-9]{2}-[0-9]{2}_[0-9]{6})"
    r"_[1-9][0-9]{0,9}\.log)(?:\.(?P<part>[1-5]))?"
)
_LINE = re.compile(
    r"^\d{4}-\d\d-\d\d (\d\d:\d\d:\d\d)(?:[,.]\d+)?\s+"
    r"(DEBUG|INFO|WARNING|ERROR|CRITICAL)\b", re.ASCII
)
_LEVELS = {"all": None, "error": {"ERROR", "CRITICAL"}, "warning": {"WARNING"}}
_SESSIONS = 500
_MAX_BYTES = 3 * 1024 * 1024  # RotatingFileHandler normally rolls over at 2 MiB.
_MAX_LINE = 8192


def _linked(info):
    return (stat.S_ISLNK(info.st_mode) or
            bool(getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT))


def _regular(info):
    return stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and not _linked(info)


def _parse(name):
    match = _NAME.fullmatch(name)
    if not match:
        return None
    try:
        stamp = datetime.strptime(match["stamp"], "%Y-%m-%d_%H-%M-%S_%f")
    except ValueError:
        return None
    return match["base"], stamp, int(match["part"] or 0)


def _records(data):
    """Read newest first. Older formatters wrote tracebacks on subsequent lines."""
    end = len(data)
    suffix = ""
    while end:
        start = data.rfind(b"\n", 0, end) + 1
        raw = data[start:end].rstrip(b"\r")
        end = start - 1 if start else 0
        if not raw:
            continue
        line = raw.decode("utf-8", errors="replace").removeprefix("\ufeff")
        match = _LINE.match(line)
        if not match:
            suffix = (" | " + line + suffix)[:_MAX_LINE + 4]
            continue
        yield match[1], match[2], line + suffix
        suffix = ""
    if suffix:
        yield "", "INFO", suffix[3:]


def _validate_query(level, query, offset, limit):
    if (not isinstance(level, str) or level not in _LEVELS or
            not isinstance(query, str) or len(query) > 256 or
            type(offset) is not int or offset < 0 or
            type(limit) is not int or not 1 <= limit <= 100):
        raise ValueError("Invalid log query")


def _read_tail(file, expected):
    """Recheck the open file's identity, then return only complete trailing lines."""
    with file.open("rb") as stream:
        actual = os.fstat(stream.fileno())
        if not _regular(actual) or not os.path.samestat(expected, actual):
            raise OSError("Log file changed during read")
        start = max(0, actual.st_size - _MAX_BYTES)
        stream.seek(start)
        data = stream.read(_MAX_BYTES)
    if start:
        return data.partition(b"\n")[2], True
    return data, False


def _matches(text, keyword, operation):
    if operation:
        return operation.search(text.partition(" | ")[0]) is not None
    return not keyword or keyword in text.casefold() or keyword in log_title(text).casefold()


class LogArchive:
    def __init__(self, folder: Path, current: Path | None = None):
        self.folder = Path(folder).absolute()
        self.current = None
        if current is not None:
            file = Path(current).absolute()
            parsed = _parse(file.name)
            if file.parent == self.folder and parsed and not parsed[2]:
                self.current = parsed[0]

    def _check_folder(self):
        info = self.folder.lstat()
        if not stat.S_ISDIR(info.st_mode) or _linked(info):
            raise PermissionError("Invalid log directory")

    def directory(self) -> Path:
        """Only expose the configured folder after checking it still exists."""
        self._check_folder()
        return self.folder

    def _files(self):
        try:
            self._check_folder()
        except FileNotFoundError:
            return
        with os.scandir(self.folder) as listing:
            for entry in listing:
                parsed = _parse(entry.name)
                if not parsed:
                    continue
                base, stamp, part = parsed
                if base != self.current and not base.startswith("shanji_"):
                    continue
                try:
                    # DirEntry.stat on Windows does not populate st_nlink.
                    info = os.lstat(entry.path)
                except (FileNotFoundError, PermissionError):
                    continue
                if _regular(info):
                    yield base, stamp, part, info

    def sessions(self):
        # At most six files per launch. Bound metadata even with years of history.
        latest = nlargest(_SESSIONS * 6, self._files(),
                          key=lambda row: (row[0] == self.current, row[1], row[0]))
        result = {}
        for base, stamp, _, info in latest:
            if base not in result:
                if len(result) == _SESSIONS:
                    break
                result[base] = dict(id=base, stamp=stamp.isoformat(" ", timespec="seconds"),
                                    size=0, parts=0, current=base == self.current)
            result[base]["size"] += info.st_size
            result[base]["parts"] += 1
        return list(result.values())

    def _parts(self, session_id):
        parsed = _parse(session_id) if isinstance(session_id, str) else None
        if (not parsed or parsed[2] or
                session_id != self.current and not session_id.startswith("shanji_")):
            raise ValueError("Invalid log session")
        self._check_folder()
        found = False
        for part in range(6):
            file = self.folder / (session_id + (f".{part}" if part else ""))
            try:
                info = os.lstat(file)
            except FileNotFoundError:
                continue
            if _regular(info):
                found = True
                yield file, info
        if not found:
            raise FileNotFoundError("Log session no longer exists")

    def path(self, session_id: str) -> Path:
        return next(self._parts(session_id))[0]

    def entries(self, session_id: str, level="all", query="", offset=0, limit=60):
        _validate_query(level, query, offset, limit)
        wanted, keyword = _LEVELS[level], query.strip().casefold()
        # A drill-down for save-1 must not bring back save-10.
        operation = (re.compile(r"\b" + re.escape(keyword) + r"\b", re.I)
                     if re.fullmatch(r"op=[a-z]+-[0-9]+", keyword) else None)
        result = dict(rows=[], more=False, truncated=False)
        for file, expected in self._parts(session_id):
            data, truncated = _read_tail(file, expected)
            result["truncated"] |= truncated
            for when, severity, text in _records(data):
                if wanted and severity not in wanted:
                    continue
                if not _matches(text, keyword, operation):
                    continue
                if offset:
                    offset -= 1
                    continue
                if len(result["rows"]) == limit:
                    result["more"] = True
                    return result
                if len(text) > _MAX_LINE:
                    text = text[:_MAX_LINE - 1] + "…"
                    result["truncated"] = True
                result["rows"].append(dict(time=when, level=severity, text=text, title=log_title(text)))
        return result

    def old_files(self, days: int) -> list[Path]:
        """Preview only. Exclude current, future-dated and recently written files."""
        if type(days) is not int or not 1 <= days <= 36500:
            raise ValueError("Invalid retention period")
        cutoff = datetime.now() - timedelta(days=days)
        timestamp = cutoff.timestamp()
        return [self.folder / (base + (f".{part}" if part else ""))
                for base, stamp, part, info in self._files()
                if base != self.current and stamp < cutoff and info.st_mtime < timestamp]
