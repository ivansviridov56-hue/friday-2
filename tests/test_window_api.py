import pytest

from friday.text_input import TextInput
from friday.window_api import WindowApi
from friday.window_controls import WindowControls


def make_api():
    received: list[str] = []
    text_input = TextInput()
    text_input.set_handler(lambda text: received.append(text) or True)
    calls: list[str] = []
    controls = WindowControls()
    controls.bind(
        lambda: calls.append("minimize"),
        lambda: calls.append("close"),
        lambda w, h: calls.append(f"resize {w}x{h}"),
    )
    return WindowApi(text_input, controls), received, calls


def test_submit_text_is_forwarded():
    api, received, _ = make_api()
    assert api.submit_text("привет") is True
    assert received == ["привет"]


@pytest.mark.parametrize("value", [None, 5, ["a"]])
def test_non_text_is_rejected(value):
    api, received, _ = make_api()
    assert api.submit_text(value) is False
    assert received == []


def test_minimize_is_forwarded():
    api, _, calls = make_api()
    assert api.minimize_window() is True
    assert calls == ["minimize"]


def test_close_is_forwarded():
    api, _, calls = make_api()
    assert api.close_window() is True
    assert calls == ["close"]


def test_public_methods_are_the_whole_page_api():
    names = {name for name in dir(WindowApi) if not name.startswith("_")}
    assert names == {
        "submit_text",
        "debug_log",
        "minimize_window",
        "close_window",
        "resize_window",
        "get_settings",
        "set_theme",
        "set_transparency",
        "set_circles_style",
        "set_island_look",
        "set_island_edge",
        "set_eye_music",
        "set_eye_bass",
        "set_eye_sensitivity",
        "set_edge_sensitivity",
        "set_island_transparency",
        "set_island_view",
        "set_island_edge_look",
        "set_island_noise",
        "set_island_glass",
        "set_lyrics",
        "set_island_expand",
        "set_island_hotkey",
        "set_island_notifications",
        "set_island_notif_style",
        "set_island_language",
        "set_island_caps",
        "toggle_music",
    }


def test_resize_is_forwarded():
    api, _, calls = make_api()
    assert api.resize_window(500, 600) is True
    assert calls == ["resize 500x600"]


@pytest.mark.parametrize("value", [None, "500", True, float("nan")])
def test_resize_rejects_non_numbers(value):
    api, _, calls = make_api()
    assert api.resize_window(value, 600) is False
    assert calls == []


def test_set_transparency_is_forwarded():
    from friday.settings_service import SettingsService
    from friday.ui_events import UiEventBus

    class Store:
        def load(self):
            return {}

        def save(self, values):
            pass

    service = SettingsService(UiEventBus(), Store(), {})
    api = WindowApi(TextInput(), WindowControls(), service)
    assert api.set_transparency(30) is True
    assert service.snapshot()["percents"]["classic"] == 30


@pytest.mark.parametrize("value", [None, "30", True, float("nan"), 101])
def test_set_transparency_rejects_bad_values(value):
    api, _, _ = make_api()
    assert api.set_transparency(value) is False


def test_set_island_edge_is_forwarded_and_rejects_non_strings():
    from friday.settings_service import SettingsService
    from friday.ui_events import UiEventBus

    class Store:
        def load(self):
            return {}

        def save(self, values):
            pass

    service = SettingsService(UiEventBus(), Store(), {})
    api = WindowApi(TextInput(), WindowControls(), service)
    assert api.set_island_edge("pulse") is True
    assert service.snapshot()["current"]["island_edge"] == "pulse"
    assert api.set_island_edge(123) is False


def test_set_eye_music_is_forwarded_and_rejects_non_strings():
    from friday.settings_service import SettingsService
    from friday.ui_events import UiEventBus

    class Store:
        def load(self):
            return {}

        def save(self, values):
            pass

    service = SettingsService(UiEventBus(), Store(), {})
    api = WindowApi(TextInput(), WindowControls(), service)
    assert api.set_eye_music("groove") is True
    assert service.snapshot()["current"]["eye_music"] == "groove"
    assert api.set_eye_music(True) is False


def test_set_eye_bass_is_forwarded_and_rejects_non_strings():
    from friday.settings_service import SettingsService
    from friday.ui_events import UiEventBus

    class Store:
        def load(self):
            return {}

        def save(self, values):
            pass

    service = SettingsService(UiEventBus(), Store(), {})
    api = WindowApi(TextInput(), WindowControls(), service)
    assert api.set_eye_bass("pulse") is True
    assert service.snapshot()["current"]["eye_bass"] == "pulse"
    assert api.set_eye_bass(False) is False


def test_set_sensitivity_methods_forward_and_validate():
    from friday.settings_service import SettingsService
    from friday.ui_events import UiEventBus

    saved = []

    class Store:
        def load(self):
            return {}

        def save(self, values):
            saved.append(dict(values))

    service = SettingsService(UiEventBus(), Store(), {})
    api = WindowApi(TextInput(), WindowControls(), service)

    assert api.set_eye_sensitivity(75, False) is True
    assert service.snapshot()["eye_sensitivity"] == 75
    assert saved == []
    assert api.set_eye_sensitivity(80, True) is True
    assert saved[-1]["eye_sensitivity"] == 80

    assert api.set_edge_sensitivity(25, False) is True
    assert service.snapshot()["edge_sensitivity"] == 25
    assert len(saved) == 1
    assert api.set_edge_sensitivity(35) is True
    assert saved[-1]["edge_sensitivity"] == 35

    for bad in (None, "50", True, float("nan"), 101, -1):
        assert api.set_eye_sensitivity(bad) is False
        assert api.set_edge_sensitivity(bad) is False
    assert api.set_eye_sensitivity(50, "yes") is False
    assert api.set_edge_sensitivity(50, 1) is False


def test_set_island_glass_forwards_and_rejects_non_strings():
    from friday.settings_service import SettingsService
    from friday.ui_events import UiEventBus

    class Store:
        def load(self):
            return {}

        def save(self, values):
            pass

    service = SettingsService(UiEventBus(), Store(), {})
    api = WindowApi(TextInput(), WindowControls(), service)
    assert api.set_island_glass("gloss") is True
    assert service.snapshot()["current"]["island_glass"] == "gloss"
    assert api.set_island_glass(123) is False


def test_debug_log_writes_a_line_and_rejects_non_text(caplog):
    api, _, _ = make_api()
    with caplog.at_level("INFO"):
        assert api.debug_log("use dots") is True
    assert "circles-debug: use dots" in caplog.text
    assert api.debug_log(5) is False
