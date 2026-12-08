"""Only log developer-defined events. Never serialize imported text or exceptions."""
from datetime import datetime
import logging
import os
import sys
import tempfile
import threading
import traceback
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOG = logging.getLogger("shanji")


class SafeFormatter(logging.Formatter):
    def formatException(self, info):
        kind, error, tb = info
        frames = traceback.extract_tb(tb)
        location = " -> ".join(
            f"{Path(f.filename).name}:{f.lineno} in {f.name}" for f in frames
        )
        code = getattr(error, "winerror", None) or getattr(error, "errno", None)
        return f"{kind.__name__} code={code} | {location}"


def handler_for(path, limit=2 * 1024 * 1024):
    path.parent.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(path, maxBytes=limit, backupCount=5, encoding="utf-8")
    handler.setFormatter(SafeFormatter(
        "%(asctime)s %(levelname)s pid=%(process)d %(threadName)s %(name)s %(message)s"
    ))
    return handler


def configure(mode, debug=False):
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
    sys.excepthook = lambda *info: LOG.critical("python.unhandled", exc_info=info)
    threading.excepthook = lambda args: LOG.error(
        "thread.unhandled", exc_info=(args.exc_type, args.exc_value, args.exc_traceback)
    )
    sys.unraisablehook = lambda args: LOG.error(
        "callback.unhandled", exc_info=(args.exc_type, args.exc_value, args.exc_traceback)
    )
    return Path(handler.baseFilename).parent
