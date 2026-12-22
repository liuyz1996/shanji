"""A single shortcut recognizer. It never receives text or unrelated key codes."""

MODES = ("double", "hold")
FUNCTION_KEYS = (2, 4, 7, 8, 9, 10, *range(13, 25))
KEYS = {"Alt": 18, "Control": 17, "Shift": 16,
        **{f"F{number}": 0x70 + number - 1 for number in FUNCTION_KEYS}}
TAP_MS = 300
GAP_MS = 360
HOLD_MS = 520


class Press:
    """Track only the bound key, recording sides as bits 1 and 2.

    Timestamps come from the Windows input queue. Treat a backwards clock
    (including DWORD rollover) as cancellation, never as a completed press.
    """

    def __init__(self):
        self.held = 0
        self._other_down = False
        self.cancel()

    def cancel(self):
        # Preserve held bits. Auto-repeat after a cancellation cannot rearm.
        self._press = self._first = None

    def unrelated(self, released):
        self._other_down = not released
        self.cancel()

    def event(self, side, released, now, focus, mode, allowed=True):
        repeat = self.held & side
        if released:
            self.held &= ~side
        else:
            self.held |= side
        if not allowed or not focus or self._other_down or mode not in MODES:
            self.cancel()
            return False
        if released:
            return self._release(side, now, focus, mode)
        if self.held != side:
            self.cancel()
        elif not repeat:
            pair = False
            if self._first:
                previous, at, window = self._first
                pair = side == previous and focus == window and 0 <= now - at <= GAP_MS
            self._first = None
            self._press = side, now, focus, mode, pair
        return False

    def _release(self, side, now, focus, mode):
        pending = self._press
        self.cancel()
        if not pending or self.held:
            return False
        original, started, window, method, pair = pending
        if (original, window, method) != (side, focus, mode):
            return False
        elapsed = now - started
        if mode == "hold":
            return elapsed >= HOLD_MS
        if not 0 <= elapsed <= TAP_MS:
            return False
        if not pair:
            self._first = side, now, focus
        return pair
