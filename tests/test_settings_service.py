from friday.settings_service import SettingsService
from friday.ui_events import (
    CirclesStyleChanged,
    EdgeSensitivityChanged,
    EyeBassChanged,
    EyeMusicChanged,
    EyeSensitivityChanged,
    IslandEdgeChanged,
    IslandTransparencyChanged,
    ThemeChanged,
    TransparencyChanged,
    IslandGlassChanged,
    LauncherConfigChanged,
    UiEventBus,
)


class FakeStore:
    def __init__(self, data=None):
        self.data = data or {}
        self.saved = []
        self.fail = False

    def load(self):
        return dict(self.data)

    def save(self, values):
        if self.fail:
            raise OSError("disk full")
        self.saved.append(dict(values))


def make(data=None, env=None):
    bus = UiEventBus()
    got = []
    bus.subscribe(got.append)
    store = FakeStore(data)
    return SettingsService(bus, store, env or {}), store, got


def test_env_is_used_when_nothing_saved():
    service, _, _ = make(env={"THEME": "black", "CIRCLES": "dots"})
    assert service.snapshot()["current"] == {
        "theme": "black",
        "circles": "dots",
        "island_look": "dot",
        "island_edge": "wave",
        "eye_music": "off",
        "eye_bass": "off",
        "island_view": "tint",
        "island_edge_look": "both",
        "island_noise": "off",
        "island_glass": "acrylic",
        "lyrics": "off",
        "island_expand": "off",
        "island_hotkey": "",
        "island_notifications": "off",
        "island_notif_style": "card",
        "island_language": "off",
        "island_caps": "off",
        "island_volume": "off",
        "island_volume_osd": "on",
    }


def test_saved_choice_wins_over_env():
    service, _, _ = make(
        data={"theme": "windows"}, env={"THEME": "black", "CIRCLES": "dots"}
    )
    assert service.snapshot()["current"] == {
        "theme": "windows",
        "circles": "dots",
        "island_look": "dot",
        "island_edge": "wave",
        "eye_music": "off",
        "eye_bass": "off",
        "island_view": "tint",
        "island_edge_look": "both",
        "island_noise": "off",
        "island_glass": "acrylic",
        "lyrics": "off",
        "island_expand": "off",
        "island_hotkey": "",
        "island_notifications": "off",
        "island_notif_style": "card",
        "island_language": "off",
        "island_caps": "off",
        "island_volume": "off",
        "island_volume_osd": "on",
    }


def test_unknown_env_gives_defaults():
    service, _, _ = make(env={"THEME": "pink", "CIRCLES": "sparkles"})
    assert service.snapshot()["current"] == {
        "theme": "classic",
        "circles": "classic",
        "island_look": "dot",
        "island_edge": "wave",
        "eye_music": "off",
        "eye_bass": "off",
        "island_view": "tint",
        "island_edge_look": "both",
        "island_noise": "off",
        "island_glass": "acrylic",
        "lyrics": "off",
        "island_expand": "off",
        "island_hotkey": "",
        "island_notifications": "off",
        "island_notif_style": "card",
        "island_language": "off",
        "island_caps": "off",
        "island_volume": "off",
        "island_volume_osd": "on",
    }


def test_publish_initial_sends_all_four():
    service, _, got = make(env={"THEME": "black", "CIRCLES": "blobs"})
    service.publish_initial()
    assert CirclesStyleChanged("blobs") in got
    assert ThemeChanged("black") in got
    assert TransparencyChanged(0) in got
    assert IslandEdgeChanged("wave") in got
    assert EyeMusicChanged("off") in got
    assert EyeBassChanged("off") in got
    assert EyeSensitivityChanged(50) in got
    assert EdgeSensitivityChanged(50) in got
    assert IslandGlassChanged("acrylic") in got
    assert LauncherConfigChanged({}, {}, {}) in got
    assert len(got) == 22


def test_set_theme_applies_and_saves():
    service, store, got = make()
    assert service.set_theme("windows") is True
    assert got == [
        ThemeChanged("windows"),
        TransparencyChanged(0),
        IslandTransparencyChanged(0),
    ]
    assert store.saved[-1]["theme"] == "windows"
    assert service.snapshot()["current"]["theme"] == "windows"


def test_set_circles_applies_and_saves():
    service, store, got = make()
    assert service.set_circles("equalizer") is True
    assert got == [CirclesStyleChanged("equalizer")]
    assert store.saved[-1]["circles"] == "equalizer"


def test_unknown_value_is_rejected():
    service, store, got = make()
    assert service.set_theme("pink") is False
    assert service.set_circles("sparkles") is False
    assert got == []
    assert store.saved == []
    assert service.snapshot()["current"] == {
        "theme": "classic",
        "circles": "classic",
        "island_look": "dot",
        "island_edge": "wave",
        "eye_music": "off",
        "eye_bass": "off",
        "island_view": "tint",
        "island_edge_look": "both",
        "island_noise": "off",
        "island_glass": "acrylic",
        "lyrics": "off",
        "island_expand": "off",
        "island_hotkey": "",
        "island_notifications": "off",
        "island_notif_style": "card",
        "island_language": "off",
        "island_caps": "off",
        "island_volume": "off",
        "island_volume_osd": "on",
    }


def test_save_failure_still_applies():
    service, store, got = make()
    store.fail = True
    assert service.set_theme("black") is True
    assert got == [
        ThemeChanged("black"),
        TransparencyChanged(0),
        IslandTransparencyChanged(0),
    ]
    assert service.snapshot()["current"]["theme"] == "black"


def test_snapshot_lists_choices():
    service, _, _ = make()
    snap = service.snapshot()
    assert snap["themes"] == ["classic", "windows", "black", "win11"]
    assert snap["circles"] == ["classic", "blobs", "equalizer", "dots"]


def test_default_percents_in_snapshot():
    service, _, _ = make()
    assert service.snapshot()["percents"] == {
        "classic": 0,
        "windows": 0,
        "black": 0,
        "win11": 40,
    }


def test_set_transparency_applies_and_saves_for_current_theme():
    service, store, got = make(env={"THEME": "black"})
    assert service.set_transparency(35) is True
    assert got == [TransparencyChanged(35)]
    assert store.saved[-1]["transparency"] == {"black": 35}
    assert service.snapshot()["percents"]["black"] == 35
    assert service.snapshot()["percents"]["classic"] == 0


def test_each_theme_keeps_its_own_percent():
    service, _, got = make()
    service.set_transparency(20)
    service.set_theme("win11")
    service.set_transparency(70)
    got.clear()
    service.set_theme("classic")
    assert got == [
        ThemeChanged("classic"),
        TransparencyChanged(20),
        IslandTransparencyChanged(0),
    ]
    service.set_theme("win11")
    assert got[-2] == TransparencyChanged(70)
    assert got[-1] == IslandTransparencyChanged(0)


def test_theme_change_always_sends_the_percent_of_the_new_theme():
    service, _, got = make()
    service.set_theme("windows")
    assert got == [
        ThemeChanged("windows"),
        TransparencyChanged(0),
        IslandTransparencyChanged(0),
    ]


def test_bad_percent_is_rejected():
    service, store, got = make()
    for bad in (-1, 101, None, "5", True, float("nan")):
        assert service.set_transparency(bad) is False
    assert got == []
    assert store.saved == []


def test_saved_percents_are_loaded():
    service, _, _ = make(data={"theme": "win11", "transparency": {"win11": 80}})
    assert service.snapshot()["percents"]["win11"] == 80


def test_theme_save_keeps_percents():
    service, store, _ = make()
    service.set_transparency(15)
    service.set_theme("black")
    assert store.saved[-1]["transparency"] == {"classic": 15}


def test_set_island_edge_applies_saves_and_rejects_unknown():
    service, store, got = make()
    assert service.snapshot()["island_edges"] == [
        "wave",
        "smooth",
        "contour",
        "bars",
        "pulse",
    ]
    assert service.set_island_edge("bars") is True
    assert got == [IslandEdgeChanged("bars")]
    assert store.saved[-1]["island_edge"] == "bars"
    assert service.set_island_edge("zigzag") is False


def test_set_eye_music_applies_saves_and_rejects_unknown():
    service, store, got = make()
    assert service.snapshot()["eye_music_choices"] == [
        "off",
        "groove",
        "nod",
        "sway",
        "bounce",
    ]
    assert service.set_eye_music("groove") is True
    assert got == [EyeMusicChanged("groove")]
    assert store.saved[-1]["eye_music"] == "groove"
    assert service.set_eye_music("always") is False


def test_set_eye_bass_applies_saves_and_rejects_unknown():
    service, store, got = make()
    assert service.snapshot()["eye_bass_choices"] == [
        "off",
        "pulse",
        "wink",
        "spring",
        "drop",
    ]
    assert service.set_eye_bass("spring") is True
    assert got == [EyeBassChanged("spring")]
    assert store.saved[-1]["eye_bass"] == "spring"
    assert service.set_eye_bass("mega") is False


def test_sensitivity_defaults_load_preview_and_save():
    service, store, got = make(data={"eye_sensitivity": 70, "edge_sensitivity": 30})
    snap = service.snapshot()
    assert snap["eye_sensitivity"] == 70
    assert snap["edge_sensitivity"] == 30

    assert service.set_eye_sensitivity(85, save=False) is True
    assert got == [EyeSensitivityChanged(85)]
    assert store.saved == []
    assert service.snapshot()["eye_sensitivity"] == 85

    assert service.set_eye_sensitivity(90, save=True) is True
    assert got[-1] == EyeSensitivityChanged(90)
    assert store.saved[-1]["eye_sensitivity"] == 90

    assert service.set_edge_sensitivity(15, save=False) is True
    assert got[-1] == EdgeSensitivityChanged(15)
    assert len(store.saved) == 1

    assert service.set_edge_sensitivity(20, save=True) is True
    assert got[-1] == EdgeSensitivityChanged(20)
    assert store.saved[-1]["edge_sensitivity"] == 20

    for bad in (-1, 101, None, "50", True, float("nan")):
        assert service.set_eye_sensitivity(bad) is False
        assert service.set_edge_sensitivity(bad) is False


def test_bus_replays_sensitivity_to_late_subscriber():
    bus = UiEventBus()
    service = SettingsService(bus, FakeStore(), {})
    service.set_eye_sensitivity(65)
    service.set_edge_sensitivity(40)
    got = []
    bus.subscribe(got.append)
    assert EyeSensitivityChanged(65) in got
    assert EdgeSensitivityChanged(40) in got
