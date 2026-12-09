"""Parse, validate and format saved weather cities (max 3)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

MAX_WEATHER_ALIASES = 30

MAX_WEATHER_CITIES = 3
MAX_CITY_NAME_LEN = 60


def _clean_city(text: str) -> str | None:
    cleaned = " ".join(text.split())
    if not cleaned:
        return ""
    if len(cleaned) > MAX_CITY_NAME_LEN:
        return None
    if any(ord(ch) < 32 or ch in "<>" for ch in cleaned):
        return None
    return cleaned


def parse_weather_cities(raw: object) -> list[str] | None:
    """Parse a comma-separated string or sequence of up to 3 city names.

    Returns ``None`` if input type is invalid, a city name is invalid, or more
    than ``MAX_WEATHER_CITIES`` unique non-empty cities are given.
    """
    if isinstance(raw, str):
        parts: Sequence[object] = raw.split(",")
    elif isinstance(raw, (list, tuple)):
        parts = raw
    else:
        return None

    cities: list[str] = []
    seen: set[str] = set()
    for item in parts:
        if not isinstance(item, str):
            return None
        cleaned = _clean_city(item)
        if cleaned is None:
            return None
        if not cleaned:
            continue
        key = cleaned.casefold()
        if key in seen:
            continue
        seen.add(key)
        cities.append(cleaned)
        if len(cities) > MAX_WEATHER_CITIES:
            return None
    return cities


def format_weather_cities(cities: Sequence[str]) -> str:
    """Format a sequence of cities for display in the settings input."""
    return ", ".join(cities)


def parse_weather_aliases(raw: object) -> dict[str, str] | None:
    """Parse custom user city aliases mapping (spoken -> canonical city name)."""
    if not isinstance(raw, Mapping):
        return None
    out: dict[str, str] = {}
    for raw_k, raw_v in raw.items():
        if not isinstance(raw_k, str) or not isinstance(raw_v, str):
            return None
        k = _clean_city(raw_k)
        v = _clean_city(raw_v)
        if not k or not v:
            continue
        out[k] = v
        if len(out) > MAX_WEATHER_ALIASES:
            return None
    return out
