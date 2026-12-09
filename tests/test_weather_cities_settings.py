"""Tests for Stage 48-3: weather_cities setting and Assistant settings tab."""

from __future__ import annotations

from pathlib import Path

from friday.settings_service import SettingsService
from friday.settings_store import SettingsStore
from friday.text_input import TextInput
from friday.ui_bridge import UiBridge
from friday.ui_events import UiEvent, UiEventBus, WeatherCitiesChanged
from friday.weather_cities import format_weather_cities, parse_weather_cities
from friday.window_api import WindowApi
from friday.window_controls import WindowControls

ROOT = Path(__file__).resolve().parent.parent


class _MemStore:
    def __init__(self, saved: dict | None = None) -> None:
        self.saved = dict(saved or {})
        self.writes: list[dict] = []

    def load(self) -> dict:
        return dict(self.saved)

    def save(self, values: dict) -> None:
        self.writes.append(dict(values))


def _make(saved: dict | None = None):
    bus = UiEventBus()
    events: list[UiEvent] = []
    bus.subscribe(events.append)
    store = _MemStore(saved)
    service = SettingsService(bus, store, {})
    return service, bus, events, store


def test_parse_weather_cities_normalizes_dedups_and_limits() -> None:
    assert parse_weather_cities("") == []
    assert parse_weather_cities("  ,  , ") == []
    assert parse_weather_cities(" Минск ,  Москва ") == ["Минск", "Москва"]
    assert parse_weather_cities("Минск, минск, Москва, Питер") == [
        "Минск",
        "Москва",
        "Питер",
    ]
    assert parse_weather_cities("Минск, Москва, Питер, Казань") is None
    assert parse_weather_cities(["Минск", "Москва", "Питер", "Казань"]) is None
    assert parse_weather_cities(["Минск", 123]) is None
    assert parse_weather_cities(123) is None
    assert parse_weather_cities("A" * 61) is None
    assert parse_weather_cities("Минск<script>") is None
    assert format_weather_cities(["Минск", "Москва"]) == "Минск, Москва"


def test_weather_cities_defaults_load_save_and_clear() -> None:
    service, bus, events, store = _make()
    service.publish_initial()
    assert service.weather_cities() == ()
    assert service.snapshot()["weather_cities"] == []
    assert WeatherCitiesChanged(()) in events

    assert service.set_weather_cities("Минск, Москва") is True
    assert service.weather_cities() == ("Минск", "Москва")
    assert service.snapshot()["weather_cities"] == ["Минск", "Москва"]
    assert events[-1] == WeatherCitiesChanged(("Минск", "Москва"))
    assert store.writes[-1]["weather_cities"] == ["Минск", "Москва"]

    # More than 3 cities must be rejected without changing saved value.
    assert service.set_weather_cities("Минск, Москва, Питер, Казань") is False
    assert service.weather_cities() == ("Минск", "Москва")
    assert len(store.writes) == 1

    # Clearing with empty text removes all cities and persists empty state.
    assert service.set_weather_cities("") is True
    assert service.weather_cities() == ()
    assert service.snapshot()["weather_cities"] == []
    assert events[-1] == WeatherCitiesChanged(())
    assert store.writes[-1]["weather_cities"] == []

    # Late subscriber receives the remembered WeatherCitiesChanged event.
    service.set_weather_cities("Брест")
    late: list[UiEvent] = []
    bus.subscribe(late.append)
    assert WeatherCitiesChanged(("Брест",)) in late


def test_store_roundtrip_and_invalid_cities_dropped(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    store = SettingsStore(path)
    store.save({"weather_cities": ["Минск", "Москва"]})
    assert store.load() == {"weather_cities": ["Минск", "Москва"]}

    # Empty list omits the key; invalid types or >3 are dropped.
    store.save({"theme": "black", "weather_cities": []})
    assert store.load() == {"theme": "black"}

    store.save({"theme": "black", "weather_cities": ["А", "Б", "В", "Г"]})
    assert store.load() == {"theme": "black"}

    path.write_text('{"weather_cities": "Минск"}', encoding="utf-8")
    assert store.load() == {}


def test_window_api_set_weather_cities_forwards_and_validates() -> None:
    service, _, _, _ = _make()
    api = WindowApi(TextInput(), WindowControls(), service)
    assert api.set_weather_cities("Минск, Гродно") is True
    assert service.snapshot()["weather_cities"] == ["Минск", "Гродно"]
    assert api.set_weather_cities("1, 2, 3, 4") is False
    assert service.snapshot()["weather_cities"] == ["Минск", "Гродно"]
    assert api.set_weather_cities(None) is False
    assert api.set_weather_cities(["Минск"]) is False


def test_ui_bridge_ignores_weather_cities_event() -> None:
    scripts: list[str] = []
    bridge = UiBridge(scripts.append)
    bridge.mark_ready()
    bridge.on_event(WeatherCitiesChanged(("Минск",)))
    assert scripts == []


def test_settings_ui_has_assistant_tab_and_weather_cities_controls() -> None:
    html = (ROOT / "friday/ui/index.html").read_text(encoding="utf-8")
    js = (ROOT / "friday/ui/app.js").read_text(encoding="utf-8")
    css = (ROOT / "friday/ui/styles.css").read_text(encoding="utf-8")
    assert 'id="tab-assistant"' in html
    assert 'id="pane-assistant"' in html
    assert 'id="weather-cities-input"' in html
    assert 'id="weather-cities-save"' in html
    assert 'id="weather-cities-hint"' in html
    assert 'id="weather-cities-status"' in html
    assert "set_weather_cities" in js
    assert ".setting-input" in css
    assert ".setting-feedback.is-error" in css


def test_weather_aliases_store_and_service_roundtrip(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    store = SettingsStore(path)
    store.save({"theme": "black", "weather_aliases": {"домой": "Брест"}})
    assert store.load() == {"theme": "black", "weather_aliases": {"домой": "Брест"}}
    service, _, _, mem_store = _make(saved={"weather_aliases": {"домой": "Брест"}})
    assert service.weather_aliases() == {"домой": "Брест"}
    assert service.set_weather_cities("Минск") is True
    assert mem_store.writes[-1]["weather_aliases"] == {"домой": "Брест"}
