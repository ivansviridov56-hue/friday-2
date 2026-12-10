"""The user's choices (theme, circles look): saved file first, .env second."""

from __future__ import annotations

import copy
import logging
import threading
from collections.abc import Mapping
from typing import Any, Callable, Protocol

from friday.eye_groove import (
    DEFAULT_EYE_BASS,
    DEFAULT_EYE_MUSIC,
    DEFAULT_EYE_SENSITIVITY,
    EYE_BASS_CHOICES,
    EYE_MUSIC_CHOICES,
    sensitivity_or_default,
)
from friday.island_looks import DEFAULT_LOOK, LOOKS
from friday.island_edges import (
    DEFAULT_EDGE,
    EDGES,
    edge_sensitivity_or_default,
)
from friday.circles_style import CIRCLE_STYLES, parse_circles_style
from friday.island_notif import DEFAULT_STYLE as DEFAULT_NOTIF_STYLE, STYLES as NOTIF_STYLES
from friday.settings_store import CHOICES, TOGGLE_CHOICES
from friday.theme import THEMES, parse_theme
from friday.launcher_catalog import (
    MAX_SCENE_STEPS,
    parse_launcher_scene_aliases,
    parse_launcher_scenes,
    parse_launcher_targets,
)
from friday.launcher_defaults import DEFAULT_TARGETS
from friday.weather_cities import parse_weather_aliases, parse_weather_cities
from friday.ui_events import (
    CirclesStyleChanged,
    EdgeSensitivityChanged,
    EyeBassChanged,
    EyeMusicChanged,
    EyeSensitivityChanged,
    IslandEdgeChanged,
    IslandLookChanged,
    IslandTransparencyChanged,
    IslandViewChanged,
    IslandGlassChanged,
    LauncherConfigChanged,
    LyricsModeChanged,
    IslandCapsChanged,
    IslandVolumeChanged,
    IslandVolumeOsdChanged,
    IslandExpandChanged,
    IslandLanguageChanged,
    IslandNotifStyleChanged,
    IslandNotificationsChanged,
    ThemeChanged,
    TransparencyChanged,
    UiEvent,
    UiEventBus,
    WeatherCitiesChanged,
)
from friday.transparency import clean_percents, parse_percent, percent_for
from friday.island_transparency import default_percent as island_default_percent
from friday.island_matte import (
    DEFAULT_EDGE_LOOK,
    DEFAULT_VIEW,
    EDGE_LOOKS,
    VIEWS,
    edge_look_from_env,
    view_from_env,
)
from friday.island_noise import NOISE_CHOICES, noise_choice_from_env
from friday.island_glass import GLASS_MODES, glass_mode_from_env
from friday.lyrics_view import MODES as LYRICS_MODES, mode_or_default
from friday.hotkey_spec import normalize_hotkey
from friday.island_expand import MODES as EXPAND_MODES, mode_or_default as expand_or_default

log = logging.getLogger(__name__)


class Store(Protocol):
    def load(self) -> dict[str, Any]: ...

    def save(self, values: Mapping[str, Any]) -> None: ...


class SettingsService:
    def __init__(
        self, bus: UiEventBus, store: Store, env: Mapping[str, str | None]
    ) -> None:
        self._bus = bus
        self._store = store
        self._lock = threading.Lock()
        saved = store.load()
        text_env = {k: v for k, v in env.items() if isinstance(v, str)}
        self._values: dict[str, str] = {
            "theme": saved.get("theme") or parse_theme(env.get("THEME")),
            "circles": saved.get("circles") or parse_circles_style(env.get("CIRCLES")),
            "island_look": saved.get("island_look") or DEFAULT_LOOK,
            "island_edge": saved.get("island_edge") or DEFAULT_EDGE,
            "eye_music": saved.get("eye_music") or DEFAULT_EYE_MUSIC,
            "eye_bass": saved.get("eye_bass") or DEFAULT_EYE_BASS,
            "island_view": saved.get("island_view") or view_from_env(text_env),
            "island_edge_look": saved.get("island_edge_look")
            or edge_look_from_env(text_env),
            "island_noise": saved.get("island_noise")
            or noise_choice_from_env(text_env),
            "island_glass": saved.get("island_glass") or glass_mode_from_env(text_env),
            "lyrics": saved.get("lyrics")
            or mode_or_default(env.get("FRIDAY_ISLAND_LYRICS")),
            "island_expand": expand_or_default(saved.get("island_expand")),
            "island_hotkey": saved.get("island_hotkey") or "",
            "island_notifications": saved.get("island_notifications") or "off",
            "island_notif_style": saved.get("island_notif_style") or DEFAULT_NOTIF_STYLE,
            "island_language": saved.get("island_language") or "off",
            "island_caps": saved.get("island_caps") or "off",
            "island_volume": saved.get("island_volume") or "off",
            "island_volume_osd": saved.get("island_volume_osd") or "on",
        }
        self._percents: dict[str, int] = clean_percents(saved.get("transparency"))
        self._island_percents: dict[str, int] = clean_percents(
            saved.get("island_transparency")
        )
        self._sensitivities: dict[str, int] = {
            "eye_sensitivity": sensitivity_or_default(
                saved.get("eye_sensitivity"), DEFAULT_EYE_SENSITIVITY
            ),
            "edge_sensitivity": edge_sensitivity_or_default(
                saved.get("edge_sensitivity")
            ),
        }
        self._weather_cities: tuple[str, ...] = tuple(saved.get("weather_cities") or ())
        self._weather_aliases: dict[str, str] = parse_weather_aliases(saved.get("weather_aliases")) or {}
        self._launcher_targets: dict[str, dict[str, Any]] = (
            parse_launcher_targets(saved.get("launcher_targets")) or {}
        )
        self._launcher_scenes: dict[str, list[dict[str, Any]]] = (
            parse_launcher_scenes(saved.get("launcher_scenes")) or {}
        )
        self._launcher_scene_aliases: dict[str, list[str]] = (
            parse_launcher_scene_aliases(saved.get("launcher_scene_aliases")) or {}
        )

    def _island_percent(self, theme: str) -> int:
        """Island transparency of a theme; the caller holds the lock."""
        return self._island_percents.get(theme, island_default_percent(theme))

    def publish_initial(self) -> None:
        """Send the starting choices to the window (the bus remembers them)."""
        with self._lock:
            values = dict(self._values)
            percent = percent_for(values["theme"], self._percents)
            island_percent = self._island_percent(values["theme"])
            sens = dict(self._sensitivities)
            cities = self._weather_cities
            targets = copy.deepcopy(self._launcher_targets)
            scenes = copy.deepcopy(self._launcher_scenes)
            scene_aliases = copy.deepcopy(self._launcher_scene_aliases)
        self._bus.publish(CirclesStyleChanged(values["circles"]))
        self._bus.publish(ThemeChanged(values["theme"]))
        self._bus.publish(TransparencyChanged(percent))
        self._bus.publish(IslandTransparencyChanged(island_percent))
        self._bus.publish(self._view_event(values))
        self._bus.publish(IslandGlassChanged(values["island_glass"]))
        self._bus.publish(LyricsModeChanged(values["lyrics"]))
        self._bus.publish(self._expand_event(values))
        self._bus.publish(IslandLookChanged(values["island_look"]))
        self._bus.publish(IslandEdgeChanged(values["island_edge"]))
        self._bus.publish(EyeMusicChanged(values["eye_music"]))
        self._bus.publish(EyeBassChanged(values["eye_bass"]))
        self._bus.publish(EyeSensitivityChanged(sens["eye_sensitivity"]))
        self._bus.publish(EdgeSensitivityChanged(sens["edge_sensitivity"]))
        self._bus.publish(
            IslandNotificationsChanged(values["island_notifications"] == "on")
        )
        self._bus.publish(IslandNotifStyleChanged(values["island_notif_style"]))
        self._bus.publish(IslandLanguageChanged(values["island_language"] == "on"))
        self._bus.publish(IslandCapsChanged(values["island_caps"] == "on"))
        self._bus.publish(IslandVolumeChanged(values["island_volume"] == "on"))
        self._bus.publish(IslandVolumeOsdChanged(values["island_volume_osd"] == "on"))
        self._bus.publish(WeatherCitiesChanged(cities))
        self._bus.publish(LauncherConfigChanged(targets, scenes, scene_aliases))

    @staticmethod
    def _view_event(values: Mapping[str, str]) -> IslandViewChanged:
        return IslandViewChanged(
            values["island_view"], values["island_edge_look"], values["island_noise"]
        )

    def set_island_view(self, name: str) -> bool:
        return self._set_view_key("island_view", name)

    def set_island_edge_look(self, name: str) -> bool:
        return self._set_view_key("island_edge_look", name)

    def set_island_noise(self, name: str) -> bool:
        return self._set_view_key("island_noise", name)

    def set_island_glass(self, name: str) -> bool:
        return self._set("island_glass", name, IslandGlassChanged)

    def _set_view_key(self, key: str, name: str) -> bool:
        if name not in CHOICES[key]:
            return False
        with self._lock:
            self._values[key] = name
            values = self._to_save()
            event = self._view_event(self._values)
        self._bus.publish(event)
        self._save(values)
        return True

    def set_theme(self, name: str) -> bool:
        if not self._set("theme", name, ThemeChanged):
            return False
        with self._lock:
            theme = self._values["theme"]
            percent = percent_for(theme, self._percents)
            island_percent = self._island_percent(theme)
        self._bus.publish(TransparencyChanged(percent))
        self._bus.publish(IslandTransparencyChanged(island_percent))
        return True

    def set_transparency(self, percent: object, save: bool = True) -> bool:
        """Set the transparency of the CURRENT theme; `save=False` only previews."""
        value = parse_percent(percent)
        if value is None:
            return False
        with self._lock:
            self._percents[self._values["theme"]] = value
            values = self._to_save() if save else None
        self._bus.publish(TransparencyChanged(value))
        if values is not None:
            self._save(values)
        return True

    def set_island_transparency(self, percent: object, save: bool = True) -> bool:
        """Set the island transparency of the CURRENT theme; `save=False` only previews."""
        value = parse_percent(percent)
        if value is None:
            return False
        with self._lock:
            self._island_percents[self._values["theme"]] = value
            values = self._to_save() if save else None
        self._bus.publish(IslandTransparencyChanged(value))
        if values is not None:
            self._save(values)
        return True

    @staticmethod
    def _expand_event(values: Mapping[str, str]) -> IslandExpandChanged:
        return IslandExpandChanged(values["island_expand"], values["island_hotkey"])

    def set_island_expand(self, name: str) -> bool:
        """How the island panel opens: 'off', 'hover', 'keys' or 'both'."""
        if name not in EXPAND_MODES:
            return False
        with self._lock:
            self._values["island_expand"] = name
            values = self._to_save()
            event = self._expand_event(self._values)
        self._bus.publish(event)
        self._save(values)
        return True

    def set_island_hotkey(self, text: str) -> bool:
        """Hotkey that opens and closes the panel; "" clears it, bad text is refused."""
        hotkey = normalize_hotkey(text)
        if hotkey is None:
            return False
        with self._lock:
            self._values["island_hotkey"] = hotkey
            values = self._to_save()
            event = self._expand_event(self._values)
        self._bus.publish(event)
        self._save(values)
        return True

    def set_circles(self, name: str) -> bool:
        return self._set("circles", name, CirclesStyleChanged)

    def set_island_look(self, name: str) -> bool:
        return self._set("island_look", name, IslandLookChanged)

    def set_island_edge(self, name: str) -> bool:
        return self._set("island_edge", name, IslandEdgeChanged)

    def set_eye_music(self, name: str) -> bool:
        return self._set("eye_music", name, EyeMusicChanged)

    def set_eye_bass(self, name: str) -> bool:
        return self._set("eye_bass", name, EyeBassChanged)

    def set_lyrics(self, name: str) -> bool:
        return self._set("lyrics", name, LyricsModeChanged)

    def set_island_notifications(self, name: str) -> bool:
        return self._set(
            "island_notifications",
            name,
            lambda v: IslandNotificationsChanged(v == "on"),
        )

    def set_island_notif_style(self, name: str) -> bool:
        return self._set("island_notif_style", name, IslandNotifStyleChanged)

    def set_island_language(self, name: str) -> bool:
        return self._set(
            "island_language", name, lambda v: IslandLanguageChanged(v == "on")
        )

    def set_island_caps(self, name: str) -> bool:
        return self._set("island_caps", name, lambda v: IslandCapsChanged(v == "on"))

    def set_island_volume(self, name: str) -> bool:
        return self._set(
            "island_volume", name, lambda v: IslandVolumeChanged(v == "on")
        )

    def set_island_volume_osd(self, name: str) -> bool:
        return self._set(
            "island_volume_osd", name, lambda v: IslandVolumeOsdChanged(v == "on")
        )

    def set_eye_sensitivity(self, percent: object, save: bool = True) -> bool:
        """Set eye dance sensitivity 0..100%; `save=False` previews without writing disk."""
        return self._set_sensitivity(
            "eye_sensitivity", percent, EyeSensitivityChanged, save=save
        )

    def set_edge_sensitivity(self, percent: object, save: bool = True) -> bool:
        """Set island music-edge sensitivity 0..100%; `save=False` previews without writing disk."""
        return self._set_sensitivity(
            "edge_sensitivity", percent, EdgeSensitivityChanged, save=save
        )

    def weather_cities(self) -> tuple[str, ...]:
        """Saved weather cities (up to 3)."""
        with self._lock:
            return self._weather_cities

    def weather_aliases(self) -> dict[str, str]:
        """Saved custom city aliases from data/settings.json."""
        with self._lock:
            return dict(self._weather_aliases)

    def set_weather_cities(self, raw: object) -> bool:
        """Validate and save up to 3 weather cities; invalid or >3 is rejected."""
        cities = parse_weather_cities(raw)
        if cities is None:
            return False
        next_cities = tuple(cities)
        with self._lock:
            self._weather_cities = next_cities
            values = self._to_save()
        self._bus.publish(WeatherCitiesChanged(next_cities))
        self._save(values)
        return True

    def launcher_targets(self) -> dict[str, dict[str, Any]]:
        """Saved custom launcher targets from data/settings.json."""
        with self._lock:
            return copy.deepcopy(self._launcher_targets)

    def launcher_scenes(self) -> dict[str, list[dict[str, Any]]]:
        """Saved custom launcher scenes from data/settings.json."""
        with self._lock:
            return copy.deepcopy(self._launcher_scenes)

    def launcher_scene_aliases(self) -> dict[str, list[str]]:
        """Saved custom launcher scene aliases from data/settings.json."""
        with self._lock:
            return copy.deepcopy(self._launcher_scene_aliases)

    def set_launcher_targets(self, raw: object) -> bool:
        """Validate and save custom launcher targets; invalid mapping is rejected."""
        parsed = parse_launcher_targets(raw)
        if parsed is None:
            return False
        with self._lock:
            self._launcher_targets = parsed
            values = self._to_save()
            event = LauncherConfigChanged(
                copy.deepcopy(self._launcher_targets),
                copy.deepcopy(self._launcher_scenes),
                copy.deepcopy(self._launcher_scene_aliases),
            )
        self._bus.publish(event)
        self._save(values)
        return True

    def set_launcher_scenes(self, raw: object, aliases: object = None) -> bool:
        """Validate and save custom launcher scenes (and optional aliases)."""
        parsed = parse_launcher_scenes(raw)
        if parsed is None:
            return False
        parsed_aliases: dict[str, list[str]] | None = None
        if aliases is not None:
            parsed_aliases = parse_launcher_scene_aliases(aliases)
            if parsed_aliases is None:
                return False
        with self._lock:
            self._launcher_scenes = parsed
            if parsed_aliases is not None:
                self._launcher_scene_aliases = {
                    name: vals for name, vals in parsed_aliases.items() if name in parsed
                }
            else:
                self._launcher_scene_aliases = {
                    name: vals
                    for name, vals in self._launcher_scene_aliases.items()
                    if name in parsed
                }
            values = self._to_save()
            event = LauncherConfigChanged(
                copy.deepcopy(self._launcher_targets),
                copy.deepcopy(self._launcher_scenes),
                copy.deepcopy(self._launcher_scene_aliases),
            )
        self._bus.publish(event)
        self._save(values)
        return True

    def snapshot(self) -> dict:
        """Current choices and the lists of allowed values, for the settings panel."""
        with self._lock:
            current = dict(self._values)
            percents = {t: percent_for(t, self._percents) for t in THEMES}
            island_percents = {t: self._island_percent(t) for t in THEMES}
            sens = dict(self._sensitivities)
            cities = list(self._weather_cities)
            targets = copy.deepcopy(self._launcher_targets)
            scenes = copy.deepcopy(self._launcher_scenes)
            scene_aliases = copy.deepcopy(self._launcher_scene_aliases)
        return {
            "current": current,
            "themes": list(THEMES),
            "circles": list(CIRCLE_STYLES),
            "island_looks": list(LOOKS),
            "island_edges": list(EDGES),
            "eye_music_choices": list(EYE_MUSIC_CHOICES),
            "eye_bass_choices": list(EYE_BASS_CHOICES),
            "percents": percents,
            "island_percents": island_percents,
            "eye_sensitivity": sens["eye_sensitivity"],
            "edge_sensitivity": sens["edge_sensitivity"],
            "island_views": list(VIEWS),
            "island_edge_looks": list(EDGE_LOOKS),
            "island_noises": list(NOISE_CHOICES),
            "island_glass_modes": list(GLASS_MODES),
            "lyrics_modes": list(LYRICS_MODES),
            "island_expand_modes": list(EXPAND_MODES),
            "island_toggle_choices": list(TOGGLE_CHOICES),
            "island_notif_styles": list(NOTIF_STYLES),
            "weather_cities": cities,
            "launcher_targets": targets,
            "launcher_scenes": scenes,
            "launcher_scene_aliases": scene_aliases,
            "launcher_builtin_targets": [
                {"key": t.key, "label": t.label, "kind": t.kind}
                for t in DEFAULT_TARGETS
            ],
            "launcher_max_scene_steps": MAX_SCENE_STEPS,
        }

    def _to_save(self) -> dict[str, Any]:
        """What goes to the file; the caller holds the lock."""
        data: dict[str, Any] = {
            **self._values,
            **self._sensitivities,
            "transparency": dict(self._percents),
            "island_transparency": dict(self._island_percents),
            "weather_cities": list(self._weather_cities),
        }
        if self._weather_aliases:
            data["weather_aliases"] = dict(self._weather_aliases)
        if self._launcher_targets:
            data["launcher_targets"] = copy.deepcopy(self._launcher_targets)
        if self._launcher_scenes:
            data["launcher_scenes"] = copy.deepcopy(self._launcher_scenes)
        if self._launcher_scene_aliases:
            data["launcher_scene_aliases"] = copy.deepcopy(
                self._launcher_scene_aliases
            )
        return data

    def _set_sensitivity(
        self,
        key: str,
        percent: object,
        make_event: Callable[[int], UiEvent],
        *,
        save: bool = True,
    ) -> bool:
        value = parse_percent(percent)
        if value is None:
            return False
        with self._lock:
            self._sensitivities[key] = value
            values = self._to_save() if save else None
        self._bus.publish(make_event(value))
        if values is not None:
            self._save(values)
        return True

    def _save(self, values: Mapping[str, Any]) -> None:
        try:
            self._store.save(values)
        except OSError:
            log.exception("could not save settings")

    def _set(self, key: str, name: str, make_event: Callable[[str], UiEvent]) -> bool:
        if name not in CHOICES[key]:
            return False
        with self._lock:
            self._values[key] = name
            values = self._to_save()
        self._bus.publish(make_event(name))
        self._save(values)
        return True
