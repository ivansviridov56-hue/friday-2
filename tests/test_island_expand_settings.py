from friday.island_expand import (
    DEFAULT_MODE,
    MODES,
    hover_enabled,
    keys_enabled,
    mode_or_default,
)
from friday.settings_service import SettingsService
from friday.settings_store import SettingsStore
from friday.ui_bridge import UiBridge
from friday.text_input import TextInput
from friday.ui_events import IslandExpandChanged, UiEventBus
from friday.window_api import WindowApi
from friday.window_controls import WindowControls


class FakeStore:
    def __init__(self, data=None):
        self.data = data or {}
        self.saved = []

    def load(self):
        return dict(self.data)

    def save(self, values):
        self.saved.append(dict(values))


def make(data=None):
    bus = UiEventBus()
    got = []
    bus.subscribe(got.append)
    store = FakeStore(data)
    return SettingsService(bus, store, {}), store, got, bus


def test_modes_and_default():
    assert MODES == ("off", "hover", "keys", "both")
    assert DEFAULT_MODE == "off"
    assert mode_or_default("hover") == "hover"
    assert mode_or_default("nonsense") == "off"
    assert mode_or_default(None) == "off"


def test_which_modes_listen_to_what():
    assert (hover_enabled("off"), keys_enabled("off")) == (False, False)
    assert (hover_enabled("hover"), keys_enabled("hover")) == (True, False)
    assert (hover_enabled("keys"), keys_enabled("keys")) == (False, True)
    assert (hover_enabled("both"), keys_enabled("both")) == (True, True)


def test_defaults_in_snapshot():
    service, _, _, _ = make()
    snap = service.snapshot()
    assert snap["current"]["island_expand"] == "off"
    assert snap["current"]["island_hotkey"] == ""
    assert snap["island_expand_modes"] == ["off", "hover", "keys", "both"]


def test_saved_values_are_used():
    service, _, _, _ = make({"island_expand": "both", "island_hotkey": "ctrl+alt+f"})
    current = service.snapshot()["current"]
    assert current["island_expand"] == "both"
    assert current["island_hotkey"] == "ctrl+alt+f"


def test_publish_initial_sends_expand_event():
    service, _, got, _ = make({"island_expand": "hover", "island_hotkey": "ctrl+f1"})
    service.publish_initial()
    assert IslandExpandChanged("hover", "ctrl+f1") in got


def test_set_mode_saves_and_publishes():
    service, store, got, _ = make({"island_hotkey": "ctrl+alt+f"})
    assert service.set_island_expand("keys") is True
    assert got[-1] == IslandExpandChanged("keys", "ctrl+alt+f")
    assert store.saved[-1]["island_expand"] == "keys"


def test_set_mode_rejects_unknown():
    service, store, got, _ = make()
    assert service.set_island_expand("always") is False
    assert got == [] and store.saved == []


def test_set_hotkey_normalizes_saves_and_publishes():
    service, store, got, _ = make({"island_expand": "keys"})
    assert service.set_island_hotkey("Alt+Ctrl+F") is True
    assert got[-1] == IslandExpandChanged("keys", "ctrl+alt+f")
    assert store.saved[-1]["island_hotkey"] == "ctrl+alt+f"
    assert service.snapshot()["current"]["island_hotkey"] == "ctrl+alt+f"


def test_set_hotkey_can_be_cleared():
    service, store, got, _ = make({"island_hotkey": "ctrl+f1"})
    assert service.set_island_hotkey("") is True
    assert got[-1].hotkey == ""
    assert store.saved[-1]["island_hotkey"] == ""


def test_set_hotkey_rejects_bad_text():
    service, store, got, _ = make({"island_hotkey": "ctrl+f1"})
    assert service.set_island_hotkey("f") is False
    assert got == [] and store.saved == []
    assert service.snapshot()["current"]["island_hotkey"] == "ctrl+f1"


def test_bus_remembers_last_event_for_late_listeners():
    bus = UiEventBus()
    bus.publish(IslandExpandChanged("hover", ""))
    late = []
    bus.subscribe(late.append)
    assert IslandExpandChanged("hover", "") in late


def test_store_keeps_only_valid_values(tmp_path):
    store = SettingsStore(tmp_path / "s.json")
    store.save({"island_expand": "both", "island_hotkey": "Alt+Ctrl+F"})
    assert store.load() == {"island_expand": "both", "island_hotkey": "ctrl+alt+f"}
    store.save({"island_expand": "sometimes", "island_hotkey": "f"})
    assert store.load() == {}


def test_window_api_checks_types():
    service, _, got, _ = make()
    api = WindowApi(TextInput(), WindowControls(), service)
    assert api.set_island_expand(5) is False
    assert api.set_island_hotkey(None) is False
    assert api.set_island_expand("both") is True
    assert api.set_island_hotkey("ctrl+f2") is True
    assert got[-1] == IslandExpandChanged("both", "ctrl+f2")


def test_page_ignores_expand_event():
    scripts = []
    bridge = UiBridge(scripts.append)
    bridge.mark_ready()
    bridge.on_event(IslandExpandChanged("both", "ctrl+f2"))
    assert scripts == []
