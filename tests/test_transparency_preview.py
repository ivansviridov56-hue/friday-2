"""Live preview for the window transparency slider (save=False on drag, save=True on release)."""

from __future__ import annotations

from pathlib import Path

from friday.settings_service import SettingsService
from friday.text_input import TextInput
from friday.ui_events import TransparencyChanged, UiEventBus
from friday.window_api import WindowApi
from friday.window_controls import WindowControls

JS = (Path(__file__).resolve().parent.parent / "friday" / "ui" / "app.js").read_text(
    encoding="utf-8"
)


class MemoryStore:
    def __init__(self) -> None:
        self.saved: list[dict] = []

    def load(self) -> dict:
        return {}

    def save(self, values: dict) -> None:
        self.saved.append(values)


def make_api():
    bus = UiEventBus()
    events = []
    bus.subscribe(events.append)
    store = MemoryStore()
    service = SettingsService(bus, store, {})
    api = WindowApi(TextInput(), WindowControls(), service)
    return api, service, store, events


def test_preview_publishes_without_saving_to_disk() -> None:
    api, service, store, events = make_api()
    assert api.set_transparency(45, False) is True
    assert TransparencyChanged(45) in events
    assert service.snapshot()["percents"]["classic"] == 45
    assert store.saved == []


def test_release_saves_to_disk() -> None:
    api, _service, store, _events = make_api()
    assert api.set_transparency(65, True) is True
    assert len(store.saved) == 1
    assert store.saved[0]["transparency"]["classic"] == 65


def test_api_rejects_non_bool_save() -> None:
    api, _service, _store, _events = make_api()
    assert api.set_transparency(30, "yes") is False


def test_page_sends_preview_on_input_and_save_on_change() -> None:
    assert "flushTransparency" in JS
    assert "updateTransparencySlider(transparencySlider.value, false)" in JS
    assert "updateTransparencySlider(transparencySlider.value, true)" in JS
    assert "api.set_transparency(next.value, next.save)" in JS


def test_page_ignores_echoed_updates_while_dragging() -> None:
    assert "transparencyDragging" in JS
    body = JS.split("setTransparency(percent) {", 1)[1].split("setAccent(", 1)[0]
    assert "if (transparencyDragging || transparencyPending !== null || transparencySending || performance.now() < transparencyLocalUntil)" in body


def test_css_renders_window_tint_over_clear_blur() -> None:
    ui = Path(__file__).resolve().parent.parent / "friday" / "ui"
    css = (ui / "styles.css").read_text(encoding="utf-8")
    assert "body::before" in css
    assert "--tint-rgb" in css
    assert "--transparency" in css
    for theme in ("windows.css", "black.css", "win11.css"):
        assert "--tint-rgb" in (ui / "themes" / theme).read_text(encoding="utf-8")
    win_py = (Path(__file__).resolve().parent.parent / "friday" / "window.py").read_text(
        encoding="utf-8"
    )
    assert "opacity=0.0" in win_py
    assert "BackdropTint(" not in win_py
