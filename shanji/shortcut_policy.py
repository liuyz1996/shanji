"""Persisted shortcut names and modes, independent of native virtual key codes."""

MODES = ("double", "hold")
FUNCTION_KEYS = (2, 4, 7, 8, 9, 10, *range(13, 25))
KEY_NAMES = ("Alt", "Control", "Shift", *(f"F{number}" for number in FUNCTION_KEYS))
