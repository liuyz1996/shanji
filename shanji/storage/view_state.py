"""Persist lightweight navigation separately from business snapshots.

A version-1 writer remains valid: any change to the content row atomically
invalidates the sidecar. Only a fully validated view can override that row.
"""

import json
import logging

log = logging.getLogger(__name__)


def initialize(db):
    db.execute(
        "CREATE TABLE IF NOT EXISTS workspace_view (id INTEGER PRIMARY KEY, body TEXT NOT NULL)"
    )
    # REPLACE performs an INSERT. The triggers also cover an older executable
    # editing the same workspace after the user closes this one.
    for event in ("INSERT", "UPDATE", "DELETE"):
        db.execute(
            f"CREATE TRIGGER IF NOT EXISTS invalidate_view_{event} AFTER {event} ON workspace "
            "BEGIN DELETE FROM workspace_view WHERE id=1; END"
        )


def parse(raw, count):
    state = json.loads(raw)
    if not isinstance(state, dict) or state.keys() != {"project", "tab", "usedIds"}:
        raise ValueError("Unexpected view fields")
    chosen, tab, recent = state["project"], state["tab"], state["usedIds"]
    if type(chosen) is not int or not -2 <= chosen < count:
        raise ValueError("Unknown view project")
    if type(tab) is not int or not 0 <= tab < 4:
        raise ValueError("Unknown view category")
    if (
        not isinstance(recent, list)
        or len(recent) > count
        or not all(type(i) is int and 0 <= i < count for i in recent)
        or len(set(recent)) != len(recent)
    ):
        raise ValueError("Invalid view recents")
    return state


def restore(db, data):
    if data is None:
        return
    row = db.execute("SELECT body FROM workspace_view WHERE id=1").fetchone()
    if row:
        try:
            data.update(parse(row[0], len(data["projects"])))
        except (TypeError, ValueError, RecursionError):
            log.warning("workspace.view_invalid fallback=snapshot")


def save(db, data, raw):
    if data is None:
        raise ValueError("Initialize workspace before saving navigation")
    view = parse(raw, len(data["projects"]))
    # Do not block the UI for the full content transaction timeout when
    # a second local connection is temporarily holding the database.
    timeout = db.execute("PRAGMA busy_timeout").fetchone()[0]
    db.execute("PRAGMA busy_timeout=25")
    try:
        with db:
            db.execute("INSERT OR REPLACE INTO workspace_view VALUES(1, ?)", (raw,))
    finally:
        db.execute(f"PRAGMA busy_timeout={int(timeout)}")
    data.update(view)
