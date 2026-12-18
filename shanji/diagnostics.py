"""Local diagnostics. Log control flow and source locations, never payloads."""
from collections import deque
from contextlib import contextmanager
from contextvars import ContextVar
from copy import copy
from datetime import datetime
from functools import wraps
from itertools import count
import logging
import os
from pathlib import Path
import re
import sys
import tempfile
import threading
from time import monotonic
from logging.handlers import RotatingFileHandler

LOG = logging.getLogger("shanji")
_operation = ContextVar("shanji_operation", default=None)
_numbers = count(1)
_recent = deque(maxlen=12)
_KINDS = {"capture", "load", "save", "attachment", "drag", "shortcut", "picker", "ui", "exit"}
_SYMBOL = re.compile(r"[a-zA-Z0-9_.<>]{1,120}")


@contextmanager
def operation(kind, number=None):
    """Group related calls. Resume the same number explicitly across Qt signals."""
    if kind not in _KINDS:
        raise ValueError("Unknown diagnostic operation")
    if type(number) is not int or number < 1:
        number = next(_numbers)
    token = _operation.set((kind, number))
    try:
        yield number
    finally:
        _operation.reset(token)


def current_number(kind):
    current = _operation.get()
    return current[1] if current and current[0] == kind else None


def set_debug(enabled):
    LOG.setLevel(logging.DEBUG if enabled else logging.INFO)
    LOG.info("diagnostics.level detail=%s", enabled)


def _op_label(value):
    return f"{value[0]}-{value[1]}" if value else "-"


def _recent_calls():
    now = monotonic()
    return " → ".join(f"{_op_label(op)}/{label}@-{int((now - when) * 1000)}ms"
                      for when, op, label in _recent.copy() if 0 <= now - when <= 60)


def trace_call(function):
    """Opt-in tracing for infrequent calls only. Never inspect arguments or results."""
    logger = LOG.getChild(function.__module__.removeprefix("shanji."))
    code = function.__code__
    label = _location(code, code.co_firstlineno)

    def emit(message, *values):
        # Use the function's own declaration site, not this shared wrapper.
        record = logger.makeRecord(logger.name, logging.DEBUG, code.co_filename,
                                   code.co_firstlineno, message, values, None,
                                   func=function.__qualname__)
        logger.handle(record)

    @wraps(function)
    def traced(*args, **kwargs):
        # No frames, argument objects or return values are retained. In normal
        # mode only a fault causes these recent locations to reach the disk.
        _recent.append((monotonic(), _operation.get(), label))
        if not logger.isEnabledFor(logging.DEBUG):
            return function(*args, **kwargs)
        emit("call.enter")
        started = monotonic()
        success = False
        try:
            result = function(*args, **kwargs)
            success = True
            return result
        finally:
            emit("call.exit status=%s elapsed_ms=%.2f", "returned" if success else "raised",
                 (monotonic() - started) * 1000)
    return traced


def _symbol(value):
    return value if isinstance(value, str) and _SYMBOL.fullmatch(value) else "other"


def _location(code, line):
    name = _symbol(code.co_qualname.replace(".<locals>", ""))
    return f"{_symbol(Path(code.co_filename).name)}:{line} in {name}"


def thread_location(ident):
    """Take a bounded code-only snapshot of the requested app thread."""
    frame = sys._current_frames().get(ident)
    frames = []
    while frame is not None and len(frames) < 12:
        frames.append(_location(frame.f_code, frame.f_lineno))
        frame = frame.f_back
    return " -> ".join(reversed(frames)) or "unavailable"


def _exception(kind, error, tb):
    # Walk code objects directly. traceback formatting can load source lines
    # and include arbitrary exception messages, filenames and local variables.
    frames = deque(maxlen=12)
    while tb is not None:
        frames.append(_location(tb.tb_frame.f_code, tb.tb_lineno))
        tb = tb.tb_next
    fields = [_symbol(kind.__name__)]
    for key in ("winerror", "errno", "hresult", "sqlite_errorcode"):
        value = getattr(error, key, None)
        if type(value) is int:
            fields.append(f"{key}={value}")
    return " ".join(fields) + (" | " + " -> ".join(frames) if frames else "")


class SafeFormatter(logging.Formatter):
    def format(self, record):
        # Other handlers may already have cached an unredacted traceback.
        safe = copy(record)
        safe.exc_text = safe.stack_info = None
        safe.filename = _symbol(record.filename)
        safe.funcName = _symbol(record.funcName)
        if record.threadName not in ("MainThread", "UIAutomation", "MouseHook", "UIWatchdog"):
            safe.threadName = "worker"
        safe.op = _op_label(_operation.get())
        # One physical line per event, including the complete exception chain.
        result = super().format(safe).replace("\r", " ").replace("\n", " | ")
        if safe.levelno >= logging.ERROR and not LOG.isEnabledFor(logging.DEBUG):
            recent = _recent_calls()
            if recent:
                result += " | recent_calls=" + recent
        return result

    def formatException(self, info):
        kind, error, tb = info
        parts = [_exception(kind, error, tb)]
        seen = {id(error)}
        while error is not None and len(parts) < 4:
            cause = error.__cause__
            if cause is None and not error.__suppress_context__:
                cause = error.__context__
            if cause is None or id(cause) in seen:
                break
            seen.add(id(cause))
            parts.append(_exception(type(cause), cause, cause.__traceback__))
            error = cause
        return " | caused_by=".join(parts)


def handler_for(path, limit=2 * 1024 * 1024):
    path.parent.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(path, maxBytes=limit, backupCount=5, encoding="utf-8")
    handler.setFormatter(SafeFormatter(
        "%(asctime)s %(levelname)s pid=%(process)d %(threadName)s:%(thread)d "
        "op=%(op)s %(name)s %(filename)s:%(lineno)d %(funcName)s | %(message)s"
    ))
    return handler


def configure(mode, debug=False):
    _recent.clear()
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S_%f")
    prefix = "shanji" if mode == "desktop" else mode
    filename = f"{prefix}_{stamp}_{os.getpid()}.log"
    for existing in list(LOG.handlers):
        if isinstance(existing, RotatingFileHandler):
            LOG.removeHandler(existing)
            existing.close()
    primary = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "Shanji" / "logs"
    try:
        handler = handler_for(primary / filename)
    except OSError:
        handler = handler_for(Path(tempfile.gettempdir()) / "Shanji" / "logs" / filename)
    LOG.setLevel(logging.DEBUG if debug else logging.INFO)
    LOG.propagate = False
    LOG.addHandler(handler)
    if Path(handler.baseFilename).parent != primary:
        LOG.warning("diagnostics.fallback location=temp")
    sys.excepthook = lambda *info: LOG.critical("python.unhandled", exc_info=info)
    threading.excepthook = lambda args: LOG.error(
        "thread.unhandled", exc_info=(args.exc_type, args.exc_value, args.exc_traceback)
    )
    sys.unraisablehook = lambda args: LOG.error(
        "callback.unhandled", exc_info=(args.exc_type, args.exc_value, args.exc_traceback)
    )
    return Path(handler.baseFilename).parent
