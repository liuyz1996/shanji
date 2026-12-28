"""Bound lock waits on the UI connection without changing later write policy."""

from contextlib import contextmanager


@contextmanager
def bounded_wait(db, milliseconds):
    previous = db.execute("PRAGMA busy_timeout").fetchone()[0]
    db.execute(f"PRAGMA busy_timeout={int(milliseconds)}")
    try:
        yield
    finally:
        db.execute(f"PRAGMA busy_timeout={int(previous)}")
