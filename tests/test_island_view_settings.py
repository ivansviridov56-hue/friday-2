from unittest.mock import MagicMock
from types import SimpleNamespace

from friday.island_bridge import IslandBridge
from friday.island_noise import noise_choice_from_env, noise_level_or_none
from friday.island_process import IslandProcess
from friday.settings_service import SettingsService
from friday.settings_store import SettingsStore
from friday.ui_events import (
    IslandViewChanged,
    UiEventBus,
    IslandGlassChanged,
    WallpaperChanging,
)


class MemStore:
    def __init__(self, saved=None):
        self.saved = saved or {}
        self.writes = []

    def load(self):
        return dict(self.saved)

    def save(self, values):
        self.writes.append(dict(values))


def make(saved=None, env=None):
    bus = UiEventBus()
    events = []
    bus.subscribe(events.append)
    store = MemStore(saved)
    return SettingsService(bus, store, env or {}), events, store


def views(events):
    return [e for e in events if isinstance(e, IslandViewChanged)]


def test_defaults():
    service, events, _ = make()
    service.publish_initial()
    assert views(events)[-1] == IslandViewChanged("tint", "both", "off")


def test_env_gives_starting_values():
    env = {
        "FRIDAY_ISLAND_VIEW": "matte",
        "FRIDAY_ISLAND_EDGE": "gradient",
        "FRIDAY_ISLAND_NOISE": "light",
    }
    service, events, _ = make(env=env)
    service.publish_initial()
    assert views(events)[-1] == IslandViewChanged("matte", "gradient", "light")


def test_saved_choice_wins_over_env():
    service, events, _ = make(
        saved={"island_view": "tint"}, env={"FRIDAY_ISLAND_VIEW": "matte"}
    )
    service.publish_initial()
    assert views(events)[-1].view == "tint"


def test_setters_publish_the_whole_triple_and_save():
    service, events, store = make()
    assert service.set_island_view("matte")
    assert service.set_island_edge_look("rim")
    assert service.set_island_noise("strong")
    assert views(events)[-1] == IslandViewChanged("matte", "rim", "strong")
    assert store.writes[-1]["island_noise"] == "strong"
    assert store.writes[-1]["island_view"] == "matte"


def test_bad_values_are_refused():
    service, events, store = make()
    assert not service.set_island_view("unknown")
    assert not service.set_island_glass("blur")
    assert not service.set_island_edge_look("x")
    assert not service.set_island_noise("1")
    assert not views(events) and not store.writes


def test_snapshot_lists_choices():
    service, _, _ = make()
    snap = service.snapshot()
    assert snap["island_views"] == ["tint", "matte", "glass"]
    assert snap["island_noises"] == ["off", "light", "strong"]
    assert snap["island_glass_modes"] == ["acrylic", "mica", "gloss"]
    assert snap["current"]["island_view"] == "tint"


def test_store_drops_unknown_values(tmp_path):
    store = SettingsStore(tmp_path / "s.json")
    store.save({"island_view": "unknown", "island_noise": "light"})
    assert store.load() == {"island_noise": "light"}


def test_bus_replays_the_last_view_to_a_late_subscriber():
    bus = UiEventBus()
    bus.publish(IslandViewChanged("matte", "rim", "light"))
    late = []
    bus.subscribe(late.append)
    assert IslandViewChanged("matte", "rim", "light") in late


def test_bridge_forwards_the_event():
    island = MagicMock()
    bridge = IslandBridge(UiEventBus(), island)
    bridge._on_event(IslandViewChanged("matte", "both", "light"))
    island.set_island_view.assert_called_once_with("matte", "both", "light")


class _Stdin:
    def __init__(self):
        self.lines = []

    def write(self, line):
        self.lines.append(line)

    def flush(self):
        pass


def running_process():
    proc = IslandProcess()
    stdin = _Stdin()
    proc._proc = SimpleNamespace(stdin=stdin)
    proc._running = True
    return proc, stdin


def test_process_sends_the_view_line():
    proc, stdin = running_process()
    proc.set_island_view("matte", "rim", "off")
    assert stdin.lines == ["view matte rim off\n"]


def test_process_ignores_bad_words():
    proc, stdin = running_process()
    proc.set_island_view("mat te", "rim", "off")
    proc.set_island_view("matte", "", "off")
    proc.set_island_view("matte", "rim", None)  # type: ignore[arg-type]
    assert stdin.lines == []


def test_noise_helpers():
    assert noise_choice_from_env({"FRIDAY_ISLAND_NOISE": "1"}) == "strong"
    assert noise_choice_from_env({}) == "off"
    assert noise_level_or_none("off") is None
    assert noise_level_or_none("light") == "light"
    assert noise_level_or_none(3) is None


def test_glass_mode_settings_bridge_and_process():
    service, events, store = make(env={"FRIDAY_ISLAND_GLASS": "gloss"})
    service.publish_initial()
    assert IslandGlassChanged("gloss") in events
    assert service.set_island_glass("mica") is True
    assert events[-1] == IslandGlassChanged("mica")
    assert store.writes[-1]["island_glass"] == "mica"

    bus = UiEventBus()
    bus.publish(IslandGlassChanged("gloss"))
    late = []
    bus.subscribe(late.append)
    assert IslandGlassChanged("gloss") in late

    island = MagicMock()
    bridge = IslandBridge(UiEventBus(), island)
    bridge._on_event(IslandGlassChanged("mica"))
    bridge._on_event(WallpaperChanging())
    island.set_glass_mode.assert_called_once_with("mica")
    island.wallpaper_changing.assert_called_once_with()

    proc, stdin = running_process()
    proc.set_glass_mode("gloss")
    proc.wallpaper_changing()
    assert stdin.lines == ["glass gloss\n", "veil\n"]
