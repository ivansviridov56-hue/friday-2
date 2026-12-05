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


# RegisterHotKey modifier bits and virtual-key codes (Windows). Punctuation keys are the
# OEM codes of the physical keys, which is also what the settings page records.
_MOD_BITS = {"alt": 0x1, "ctrl": 0x2, "shift": 0x4, "win": 0x8}
_VK_NAMED = {
    "space": 0x20,
    "enter": 0x0D,
    "tab": 0x09,
    "up": 0x26,
    "down": 0x28,
    "left": 0x25,
    "right": 0x27,
    "home": 0x24,
    "end": 0x23,
    "pageup": 0x21,
    "pagedown": 0x22,
    "insert": 0x2D,
    "delete": 0x2E,
}
_VK_PUNCTUATION = {
    "`": 0xC0,
    "-": 0xBD,
    "=": 0xBB,
    "[": 0xDB,
    "]": 0xDD,
    "\\": 0xDC,
    ";": 0xBA,
    "'": 0xDE,
    ",": 0xBC,
    ".": 0xBE,
    "/": 0xBF,
}
_VK_F1 = 0x70


def hotkey_to_win(hotkey: object) -> tuple[int, int] | None:
    """(RegisterHotKey modifier bits, virtual-key code) of a hotkey text, None if it is
    empty or not valid."""
    text = normalize_hotkey(hotkey)
    if not text:
        return None
    *modifiers, key = text.split("+")
    bits = 0
    for name in modifiers:
        bits |= _MOD_BITS[name]
    if key in _VK_NAMED:
        code = _VK_NAMED[key]
    elif key in _VK_PUNCTUATION:
        code = _VK_PUNCTUATION[key]
    elif key.startswith("f") and key[1:].isdigit():
        code = _VK_F1 + int(key[1:]) - 1
    else:  # a letter or a digit: the virtual-key code is the upper-case character
        code = ord(key.upper())
    return bits, code
