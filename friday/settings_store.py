"""Saved choices of the settings screen: data/settings.json (git-ignored)."""

from __future__ import annotations

import json
import logging
import os
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from friday.eye_groove import EYE_BASS_CHOICES, EYE_MUSIC_CHOICES
from friday.island_looks import LOOKS
from friday.island_edges import EDGES
from friday.transparency import clean_percents, parse_percent
from friday.circles_style import CIRCLE_STYLES
from friday.theme import THEMES
from friday.island_matte import EDGE_LOOKS, VIEWS
from friday.island_noise import NOISE_CHOICES
from friday.island_glass import GLASS_MODES
from friday.lyrics_view import MODES as LYRICS_MODES
from friday.hotkey_spec import normalize_hotkey
from friday.island_expand import MODES as EXPAND_MODES
from friday.island_notif import STYLES as NOTIF_STYLES
from friday.launcher_catalog import (
    parse_launcher_scene_aliases,
    parse_launcher_scenes,
    parse_launcher_targets,
)
from friday.weather_cities import parse_weather_aliases, parse_weather_cities

log = logging.getLogger(__name__)

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "data" / "settings.json"

# Every saved key and the values it may have. Anything else is dropped.
CHOICES: dict[str, tuple[str, ...]] = {
    "theme": THEMES,
    "circles": CIRCLE_STYLES,
    "island_look": LOOKS,
    "island_edge": EDGES,
    "eye_music": EYE_MUSIC_CHOICES,
    "eye_bass": EYE_BASS_CHOICES,
    "island_view": VIEWS,
    "island_edge_look": EDGE_LOOKS,
    "island_noise": NOISE_CHOICES,
    "island_glass": GLASS_MODES,
    "lyrics": LYRICS_MODES,
    "island_expand": EXPAND_MODES,
    "island_notifications": ("off", "on"),
    "island_notif_style": NOTIF_STYLES,
    "island_language": ("off", "on"),
    "island_caps": ("off", "on"),
    "island_volume": ("off", "on"),
    "island_volume_osd": ("off", "on"),
}

TOGGLE_CHOICES: tuple[str, ...] = ("off", "on")


def _clean(raw: object) -> dict[str, Any]:
    if not isinstance(raw, Mapping):
        return {}
    cleaned: dict[str, Any] = {
        key: value
        for key, value in raw.items()
        if key in CHOICES and isinstance(value, str) and value in CHOICES[key]
    }
    hotkey = normalize_hotkey(raw.get("island_hotkey"))
    if hotkey:
        cleaned["island_hotkey"] = hotkey
    percents = clean_percents(raw.get("transparency"))
    if percents:
        cleaned["transparency"] = percents
    island_percents = clean_percents(raw.get("island_transparency"))
    if island_percents:
        cleaned["island_transparency"] = island_percents
    for key in ("eye_sensitivity", "edge_sensitivity"):
        val = parse_percent(raw.get(key))
        if val is not None:
            cleaned[key] = val
    raw_cities = raw.get("weather_cities")
    if isinstance(raw_cities, list):
        cities = parse_weather_cities(raw_cities)
        if cities:
            cleaned["weather_cities"] = cities
    aliases = parse_weather_aliases(raw.get("weather_aliases"))
    if aliases:
        cleaned["weather_aliases"] = aliases
    launcher_targets = parse_launcher_targets(raw.get("launcher_targets"))
    if launcher_targets:
        cleaned["launcher_targets"] = launcher_targets
    launcher_scenes = parse_launcher_scenes(raw.get("launcher_scenes"))
    if launcher_scenes:
        cleaned["launcher_scenes"] = launcher_scenes
    launcher_scene_aliases = parse_launcher_scene_aliases(
        raw.get("launcher_scene_aliases")
    )
    if launcher_scene_aliases:
        cleaned["launcher_scene_aliases"] = launcher_scene_aliases
    return cleaned


class SettingsStore:
    def __init__(self, path: Path = DEFAULT_PATH) -> None:
        self._path = path

    def load(self) -> dict[str, Any]:
        """Saved choices; a missing, broken or odd file gives an empty dict."""
        try:
            raw = json.loads(self._path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}
        except (OSError, ValueError):
            log.warning("could not read %s, ignoring it", self._path.name)
            return {}
        return _clean(raw)

    def save(self, values: Mapping[str, Any]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_suffix(".json.tmp")
        tmp.write_text(
            json.dumps(_clean(values), ensure_ascii=False, indent=2), encoding="utf-8"
        )
        os.replace(tmp, self._path)
