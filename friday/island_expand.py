"""How the island opens into its panel: by hover, by a hotkey, both or never."""

from __future__ import annotations

from friday.hotkey_spec import normalize_hotkey

MODES = ("off", "hover", "keys", "both")
DEFAULT_MODE = "off"


def mode_or_default(value: object) -> str:
    return value if isinstance(value, str) and value in MODES else DEFAULT_MODE


def hover_enabled(mode: str) -> bool:
    return mode in ("hover", "both")


def keys_enabled(mode: str) -> bool:
    return mode in ("keys", "both")


# For now the panel hotkey is fixed (user decision): the settings only show it. The page has
# the same text in ISLAND_HOTKEY (app.js), a test keeps them equal.
ISLAND_HOTKEY = "ctrl+`"
NO_HOTKEY = "-"  # in the stdin line, instead of an empty hotkey (the line is split on spaces)
ERROR_HOTKEY_ALREADY_REGISTERED = 1409


def format_expand_arg(mode: object, hotkey: object) -> str:
    """`expand` stdin argument: "<mode> <hotkey or ->"."""
    return f"{mode_or_default(mode)} {normalize_hotkey(hotkey) or NO_HOTKEY}"


def parse_expand_arg(arg: str) -> tuple[str, str]:
    """(mode, hotkey) from the `expand` stdin argument; bad parts become 'off' and ''."""
    parts = arg.split()
    mode = mode_or_default(parts[0] if parts else "")
    hotkey = parts[1] if len(parts) > 1 and parts[1] != NO_HOTKEY else ""
    return mode, normalize_hotkey(hotkey) or ""


def format_hotkey_result(ok: bool, code: int, hotkey: str) -> str:
    """The line the island prints after trying to register the hotkey."""
    return f"hotkey ok {hotkey}" if ok else f"hotkey fail {code} {hotkey}"


PANEL_CLICK_LINE = "panel click"  # printed by the island when the open panel is clicked


def parse_hotkey_result(line: str) -> tuple[bool, int, str] | None:
    """(ok, Windows error code, hotkey) from such a line, None for any other line."""
    parts = line.split()
    if len(parts) == 3 and parts[:2] == ["hotkey", "ok"]:
        return True, 0, parts[2]
    if len(parts) == 4 and parts[:2] == ["hotkey", "fail"] and parts[2].isdigit():
        return False, int(parts[2]), parts[3]
    return None


def describe_hotkey_error(code: int) -> str:
    if code == ERROR_HOTKEY_ALREADY_REGISTERED:
        return "the combination is already used by another program"
    return f"Windows error {code}"
