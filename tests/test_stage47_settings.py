"""Tests for Stage 47 settings: island_volume and island_volume_osd."""

from __future__ import annotations

from pathlib import Path

from friday.settings_service import SettingsService
from friday.settings_store import SettingsStore
from friday.text_input import TextInput
from friday.ui_bridge import UiBridge
from friday.ui_events import (
    IslandVolumeChanged,
    IslandVolumeOsdChanged,
    UiEvent,
    UiEventBus,
    VolumeIndicatorTriggered,
)
from friday.volume_keys import VolumeKeyHook, VolumeOsdSync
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


def test_volume_defaults_and_persistence(tmp_path: Path | None = None) -> None:
    service, _, events, _ = _make()
    service.publish_initial()
    snap = service.snapshot()
    assert snap["current"]["island_volume"] == "off"
    assert snap["current"]["island_volume_osd"] == "on"
    assert IslandVolumeChanged(False) in events
    assert IslandVolumeOsdChanged(True) in events

    service2, _, events2, _ = _make(
        {"island_volume": "on", "island_volume_osd": "off"}
    )
    service2.publish_initial()
    assert IslandVolumeChanged(True) in events2
    assert IslandVolumeOsdChanged(False) in events2


def test_setters_validate_publish_and_save() -> None:
    service, bus, events, store = _make()
    assert service.set_island_volume("on") is True
    assert service.set_island_volume_osd("off") is True
    assert service.set_island_volume("maybe") is False
    assert service.set_island_volume_osd("1") is False

    assert events[-2:] == [
        IslandVolumeChanged(True),
        IslandVolumeOsdChanged(False),
    ]
    assert store.writes[-1]["island_volume"] == "on"
    assert store.writes[-1]["island_volume_osd"] == "off"

    late: list[UiEvent] = []
    bus.subscribe(late.append)
    assert IslandVolumeChanged(True) in late
    assert IslandVolumeOsdChanged(False) in late


def test_store_roundtrip_and_invalid_cleanup() -> None:
    import tempfile

    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "settings.json"
        store = SettingsStore(path)
        store.save({"island_volume": "on", "island_volume_osd": "bad"})
        loaded = store.load()
        assert loaded["island_volume"] == "on"
        assert "island_volume_osd" not in loaded


def test_window_api_forwards_and_rejects_non_strings() -> None:
    service, _, _, _ = _make()
    api = WindowApi(TextInput(), WindowControls(), service)
    assert api.set_island_volume("on") is True
    assert api.set_island_volume_osd("off") is True
    assert service.snapshot()["current"]["island_volume"] == "on"
    assert service.snapshot()["current"]["island_volume_osd"] == "off"
    assert api.set_island_volume(None) is False
    assert api.set_island_volume_osd(123) is False


def test_ui_bridge_ignores_island_only_volume_events() -> None:
    scripts: list[str] = []
    bridge = UiBridge(scripts.append)
    bridge.mark_ready()
    bridge.on_event(IslandVolumeChanged(True))
    bridge.on_event(IslandVolumeOsdChanged(False))
    bridge.on_event(VolumeIndicatorTriggered(50, False))
    assert scripts == []


def test_volume_osd_sync_toggles_hook_lifecycle() -> None:
    starts = 0
    stops = 0

    class _FakeListener:
        def start(self) -> None:
            nonlocal starts
            starts += 1

        def stop(self) -> None:
            nonlocal stops
            stops += 1

    hook = VolumeKeyHook(lambda _a: None, listener_factory=lambda _cb: _FakeListener())
    sync = VolumeOsdSync(hook)

    sync.on_event(IslandVolumeChanged(False))
    sync.on_event(IslandVolumeOsdChanged(True))
    assert hook.suppress is False
    assert starts == 0

    sync.on_event(IslandVolumeChanged(True))
    assert hook.suppress is True
    assert starts == 1

    sync.on_event(IslandVolumeOsdChanged(False))
    assert hook.suppress is False
    assert stops == 1

    sync.on_event(IslandVolumeOsdChanged(True))
    assert hook.suppress is True
    assert starts == 2

    sync.on_event(IslandVolumeChanged(False))
    assert hook.suppress is False
    assert stops == 2


def test_settings_ui_has_volume_controls() -> None:
    html = (ROOT / "friday/ui/index.html").read_text(encoding="utf-8")
    js = (ROOT / "friday/ui/app.js").read_text(encoding="utf-8")
    assert 'id="opt-island-volume"' in html
    assert 'id="island-volume-rows"' in html
    assert 'id="opt-island-volume-osd"' in html
    assert "set_island_volume" in js
    assert "set_island_volume_osd" in js
