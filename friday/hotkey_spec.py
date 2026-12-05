"""Text form of a global hotkey, e.g. "ctrl+alt+f" (pure logic, no OS calls).

A combination is modifiers plus exactly one main key, written in a fixed
order, lower case. At least one modifier is required, so a hotkey can never
take a plain key away from every other program.
"""

from __future__ import annotations

MODIFIERS = ("ctrl", "alt", "shift", "win")  # canonical order

_NAMED_KEYS = (
    "space",
    "enter",
    "tab",
    "up",
    "down",
    "left",
    "right",
    "home",
    "end",
    "pageup",
    "pagedown",
    "insert",
    "delete",
)
# Punctuation keys are written as the character itself ("ctrl+`"). They are matched by the
# physical key (the page uses event.code), so "`" is also the key that types "ё" in Russian.
_PUNCTUATION = tuple("`-=[]\\;',./")
_LETTERS = tuple("abcdefghijklmnopqrstuvwxyz")
_DIGITS = tuple("0123456789")
_FUNCTION_KEYS = tuple(f"f{n}" for n in range(1, 25))
MAIN_KEYS = frozenset(_NAMED_KEYS + _LETTERS + _DIGITS + _FUNCTION_KEYS + _PUNCTUATION)

_LABELS = {"ctrl": "Ctrl", "alt": "Alt", "shift": "Shift", "win": "Win"}


def normalize_hotkey(raw: object) -> str | None:
    """Canonical text of a combination, "" for no hotkey, None if it is not valid."""
    if not isinstance(raw, str):
        return None
    text = raw.strip().lower()
    if not text:
        return ""
    parts = [part.strip() for part in text.split("+")]
    if any(not part for part in parts):
        return None
    modifiers = {part for part in parts if part in MODIFIERS}
    keys = [part for part in parts if part not in MODIFIERS]
    if not modifiers or len(set(keys)) != 1 or keys[0] not in MAIN_KEYS:
        return None
    ordered = [name for name in MODIFIERS if name in modifiers]
    return "+".join([*ordered, keys[0]])


def hotkey_label(hotkey: str) -> str:
    """Readable form for the settings screen: "ctrl+alt+f" -> "Ctrl+Alt+F"."""
    if not hotkey:
        return ""
    return "+".join(_LABELS.get(part, part.capitalize()) for part in hotkey.split("+"))
