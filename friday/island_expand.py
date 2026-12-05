"""How the island opens into its panel: by hover, by a hotkey, both or never."""

from __future__ import annotations

MODES = ("off", "hover", "keys", "both")
DEFAULT_MODE = "off"


def mode_or_default(value: object) -> str:
    return value if isinstance(value, str) and value in MODES else DEFAULT_MODE


def hover_enabled(mode: str) -> bool:
    return mode in ("hover", "both")


def keys_enabled(mode: str) -> bool:
    return mode in ("keys", "both")
