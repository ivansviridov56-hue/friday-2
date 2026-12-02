"""Island transparency per theme, in percent (0 = opaque, 100 = fully see-through).

Same idea as the window slider (friday/transparency.py), but the island keeps its own
values. Every theme starts at 0, so the island looks as before until the slider is moved.
"""

from __future__ import annotations

from collections.abc import Mapping

from friday.transparency import clean_percents, parse_percent

__all__ = [
    "DEFAULT_PERCENT",
    "clean_percents",
    "default_percent",
    "opacity_for",
    "percent_for",
]

DEFAULT_PERCENT = 0


def default_percent(theme: str) -> int:
    """Start value of a theme (the same for all themes for now)."""
    return DEFAULT_PERCENT


def percent_for(theme: str, saved: Mapping[str, int]) -> int:
    """Saved island percent of the theme, or its default."""
    percent = parse_percent(saved.get(theme))
    return percent if percent is not None else default_percent(theme)


def opacity_for(percent: int) -> float:
    """Body opacity 0.0..1.0 for a transparency percent (100 % transparent = 0.0)."""
    valid = parse_percent(percent)
    if valid is None:
        raise ValueError(f"island transparency must be 0..100, got {percent!r}")
    return (100 - valid) / 100.0
