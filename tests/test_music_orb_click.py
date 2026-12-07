"""Stage 19b-1: a click on the music circle pauses or resumes Yandex Music."""

from __future__ import annotations

from pathlib import Path

from friday.text_input import TextInput
from friday.window_api import WindowApi
from friday.window_controls import WindowControls

UI = Path(__file__).resolve().parent.parent / "friday" / "ui"
JS = (UI / "app.js").read_text(encoding="utf-8")
HTML = (UI / "index.html").read_text(encoding="utf-8")
CSS = (UI / "styles.css").read_text(encoding="utf-8")


def make_api(music_toggle=None) -> WindowApi:
    return WindowApi(TextInput(), WindowControls(), None, music_toggle=music_toggle)


def test_toggle_music_calls_the_handler() -> None:
    calls: list[str] = []
    api = make_api(lambda: calls.append("toggle"))
    assert api.toggle_music() is True
    assert calls == ["toggle"]


def test_toggle_music_without_a_handler_is_refused() -> None:
    assert make_api().toggle_music() is False


def test_each_click_is_forwarded() -> None:
    calls: list[str] = []
    api = make_api(lambda: calls.append("toggle"))
    api.toggle_music()
    api.toggle_music()
    assert calls == ["toggle", "toggle"]


def test_the_page_calls_the_api_on_click_and_keys() -> None:
    assert "api.toggle_music" in JS
    assert 'orb.addEventListener("click"' in JS
    assert '"Enter"' in JS and '" "' in JS


def test_a_hidden_circle_does_not_react() -> None:
    body = JS.split("async function toggleMusic()", 1)[1].split("}", 1)[0]
    assert 'classList.contains("hidden")' in body


def test_the_circle_is_a_labelled_button_reachable_by_keyboard() -> None:
    orb = HTML.split('id="music-orb"', 1)[1].split(">", 1)[0]
    assert 'role="button"' in orb and "aria-label=" in orb
    assert "tabIndex = 0" in JS and "tabIndex = -1" in JS


def test_the_circle_looks_clickable() -> None:
    assert "#music-orb { cursor: pointer; }" in CSS
    assert "#music-orb:hover #music-cover" in CSS
    assert "#music-orb.pressed" in CSS
    assert "#music-orb:focus-visible" in CSS
    assert "prefers-reduced-motion" in CSS


def test_the_hover_layers_are_prepared_before_the_first_hover() -> None:
    # without this the very first hover jerked while the browser built the layers
    assert "#music-orb {\n  will-change: transform;" in CSS
    cover = CSS.split("#music-cover {\n  transform: scale(1);", 1)[1].split("}", 1)[0]
    assert "will-change: transform" in cover


def test_the_hover_does_not_redraw_a_blur_or_a_shadow_every_frame() -> None:
    block = CSS.split("#music-orb {\n  will-change: transform;", 1)[1].split("}", 1)[0]
    assert "backdrop-filter: none" in block
    transition = block.split("transition:", 1)[1]
    assert "box-shadow" not in transition


def test_the_hover_light_is_a_veil_that_changes_only_its_opacity() -> None:
    assert "#music-orb::after" in CSS
    veil = CSS.split("#music-orb::after {", 1)[1].split("}", 1)[0]
    assert "opacity: 0" in veil and "will-change: opacity" in veil
    assert "transition: opacity" in veil
    assert "#music-orb:hover::after { opacity: 1; }" in CSS
    hover = CSS.split("#music-orb:hover #music-cover {", 1)[1].split("}", 1)[0]
    assert "filter" not in hover


def test_the_shadow_does_not_change_on_hover() -> None:
    rule = CSS.split("body #music-orb:hover {", 1)[1].split("}", 1)[0]
    assert "box-shadow: 0 4px 20px rgba(0, 0, 0, 0.4)" in rule
