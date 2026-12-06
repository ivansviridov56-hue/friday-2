"""Tests for Stage 45 settings: notifications, notification style, language, Caps Lock."""

from __future__ import annotations

from pathlib import Path

from friday.settings_service import SettingsService
from friday.settings_store import SettingsStore
from friday.text_input import TextInput
from friday.ui_events import (
    IslandCapsChanged,
    IslandLanguageChanged,
    IslandNotifStyleChanged,
    IslandNotificationsChanged,
    UiEvent,
    UiEventBus,
)
from friday.window_api import WindowApi
from friday.window_controls import WindowControls


class MemStore:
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
    store = MemStore(saved)
    service = SettingsService(bus, store, {})
    return service, bus, events, store


def test_defaults_are_off_and_card_style() -> None:
    service, _, events, _ = _make()
    service.publish_initial()
    snap = service.snapshot()
    assert snap["island_toggle_choices"] == ["off", "on"]
    assert snap["island_notif_styles"] == ["card", "compact"]
    assert snap["current"]["island_notifications"] == "off"
    assert snap["current"]["island_notif_style"] == "card"
    assert snap["current"]["island_language"] == "off"
    assert snap["current"]["island_caps"] == "off"
    assert IslandNotificationsChanged(False) in events
    assert IslandNotifStyleChanged("card") in events
    assert IslandLanguageChanged(False) in events
    assert IslandCapsChanged(False) in events


def test_saved_values_are_restored_and_published() -> None:
    service, _, events, _ = _make(
        {
            "island_notifications": "on",
            "island_notif_style": "compact",
            "island_language": "on",
            "island_caps": "on",
        }
    )
    service.publish_initial()
    assert IslandNotificationsChanged(True) in events
    assert IslandNotifStyleChanged("compact") in events
    assert IslandLanguageChanged(True) in events
    assert IslandCapsChanged(True) in events


def test_setters_publish_save_and_reject_invalid_values() -> None:
    service, _, events, store = _make()
    assert service.set_island_notifications("on") is True
    assert service.set_island_notif_style("compact") is True
    assert service.set_island_language("on") is True
    assert service.set_island_caps("on") is True
    assert events[-4:] == [
        IslandNotificationsChanged(True),
        IslandNotifStyleChanged("compact"),
        IslandLanguageChanged(True),
        IslandCapsChanged(True),
    ]
    assert store.writes[-1]["island_notifications"] == "on"
    assert store.writes[-1]["island_notif_style"] == "compact"
    assert store.writes[-1]["island_language"] == "on"
    assert store.writes[-1]["island_caps"] == "on"

    before = len(events)
    assert service.set_island_notifications("maybe") is False
    assert service.set_island_notif_style("wide") is False
    assert service.set_island_language("1") is False
    assert service.set_island_caps("true") is False
    assert len(events) == before


def test_store_round_trip_and_drops_bad_values(tmp_path: Path) -> None:
    store = SettingsStore(tmp_path / "settings.json")
    store.save(
        {
            "island_notifications": "on",
            "island_notif_style": "compact",
            "island_language": "off",
            "island_caps": "on",
        }
    )
    assert store.load() == {
        "island_notifications": "on",
        "island_notif_style": "compact",
        "island_language": "off",
        "island_caps": "on",
    }
    store.save(
        {
            "island_notifications": "yes",
            "island_notif_style": "tiny",
            "island_language": True,
            "island_caps": 1,
        }
    )
    assert store.load() == {}


def test_window_api_forwards_and_validates() -> None:
    service, _, _, _ = _make()
    api = WindowApi(TextInput(), WindowControls(), service)
    assert api.set_island_notifications("on") is True
    assert api.set_island_notif_style("compact") is True
    assert api.set_island_language("on") is True
    assert api.set_island_caps("on") is True
    current = service.snapshot()["current"]
    assert current["island_notifications"] == "on"
    assert current["island_notif_style"] == "compact"
    assert current["island_language"] == "on"
    assert current["island_caps"] == "on"

    assert api.set_island_notifications(True) is False
    assert api.set_island_notif_style(123) is False
    assert api.set_island_language(None) is False
    assert api.set_island_caps(["on"]) is False


def test_bus_replays_stage45_setting_events_to_late_subscriber() -> None:
    bus = UiEventBus()
    bus.publish(IslandNotificationsChanged(True))
    bus.publish(IslandNotifStyleChanged("compact"))
    bus.publish(IslandLanguageChanged(True))
    bus.publish(IslandCapsChanged(False))
    late: list[UiEvent] = []
    bus.subscribe(late.append)
    assert IslandNotificationsChanged(True) in late
    assert IslandNotifStyleChanged("compact") in late
    assert IslandLanguageChanged(True) in late
    assert IslandCapsChanged(False) in late
