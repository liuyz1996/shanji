"""Transient, tail-aligned snapshot blocks. The disk format stays version 1.

Rows in an acknowledged block are read-only. Navigation changes only the
top-level view fields. A worker may reuse a block but never edits a row in it.
"""

from dataclasses import dataclass
import json

WIDTH = 256
MIN_ROWS = 4096


def encode(value):
    """Serialize trusted structures, never splice unvalidated client JSON."""
    text = json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    try:
        return text.encode("utf-8")
    except UnicodeEncodeError:
        return json.dumps(value, separators=(",", ":"), allow_nan=False).encode("ascii")


@dataclass(frozen=True, slots=True)
class Block:
    rows: tuple
    body: bytes

    @classmethod
    def capture(cls, rows):
        return cls(tuple(rows), encode(rows)[1:-1])


def _partition(rows):
    return tuple(
        Block.capture(rows[max(0, end - WIDTH) : end])
        for end in range(len(rows), 0, -WIDTH)
    )


def _apply(changes, previous):
    if not isinstance(changes, list):
        raise ValueError("Bad block list")
    blocks, changed = [], []
    for index, patch in enumerate(changes):
        if patch is None:
            if index >= len(previous):
                raise ValueError("Missing acknowledged block")
            block = previous[index]
        else:
            if not isinstance(patch, str):
                raise ValueError("Expected encoded records")
            values = json.loads(patch)
            if not isinstance(values, list) or not 1 <= len(values) <= WIDTH:
                raise ValueError("Bad block length")
            block = Block.capture(values)
            changed.extend(values)
        if index + 1 < len(changes) and len(block.rows) != WIDTH:
            raise ValueError("Bad block alignment")
        blocks.append(block)
    return tuple(blocks), changed


def _rows(blocks):
    return [row for part in reversed(blocks) for row in part.rows]


def _parts(blocks):
    for i, part in enumerate(reversed(blocks)):
        if i:
            yield b","
        yield part.body


@dataclass(frozen=True, slots=True)
class Document:
    items: tuple
    history: tuple

    @classmethod
    def baseline(cls, data):
        if not data or len(data["items"]) + len(data["history"]) < MIN_ROWS:
            return None
        return cls(_partition(data["items"]), _partition(data["history"]))

    def serialize(self, data):
        header = {k: v for k, v in data.items() if k not in ("items", "history")}
        return b"".join(
            (
                encode(header)[:-1],
                b',"items":[',
                *_parts(self.items),
                b'],"history":[',
                *_parts(self.history),
                b"]}",
            )
        )


@dataclass(frozen=True, slots=True)
class Edit:
    previous: Document | None
    body: str

    def assemble(self):
        changes = json.loads(self.body)
        if not isinstance(changes, dict) or set(changes) != {
            "header",
            "items",
            "history",
        }:
            raise ValueError("Invalid edit payload")
        data = changes["header"]
        if not isinstance(data, dict) or "items" in data or "history" in data:
            raise ValueError("Invalid header")
        previous = self.previous or Document((), ())
        items, cards = _apply(changes["items"], previous.items)
        history, events = _apply(changes["history"], previous.history)
        data.update(items=_rows(items), history=_rows(history))
        doc = Document(items, history)
        return data, doc, {"items": cards, "history": events}
