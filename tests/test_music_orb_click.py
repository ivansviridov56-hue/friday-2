"""Stage 19b-1: a click on the music circle pauses or resumes Yandex Music."""

from __future__ import annotations

from pathlib import Path

from friday.text_input import TextInput
from friday.window_api import WindowApi
from friday.window_controls import WindowControls

UI = Path(__file__).resolve().parent.parent / "friday" / "ui"
JS = (UI / "music_orb.js").read_text(encoding="utf-8")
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


def test_the_circle_looks_clickable_and_uses_gpu_only_hover() -> None:
    assert "cursor: pointer;" in CSS
    assert "#music-orb:hover #music-cover" in CSS
    assert "#music-orb.pressed" in CSS
    assert "#music-orb:focus-visible" in CSS
    assert "prefers-reduced-motion" in CSS
    orb_block = CSS.split("#music-orb {\n  position: relative;", 1)[1].split("}", 1)[0]
    assert "box-shadow" not in orb_block
    assert "border-color" not in orb_block
    assert "#music-orb:hover { box-shadow: var(--orb-glow); }" not in CSS  # static shadow, see test_music_orb_cheap_layer


def test_the_hover_sheen_and_rim_use_gpu_opacity_only() -> None:
    assert "#music-orb::after" in CSS
    veil = CSS.split("#music-orb::after {", 1)[1].split("}", 1)[0]
    assert "opacity: 0.01;" in veil  # not 0: see test_music_orb_cheap_layer
    assert "will-change: opacity;" in veil
    assert "transition: opacity" in veil
    assert "var(--orb-stroke-hover" in veil
    assert "#music-orb:hover::after { opacity: 1; }" in CSS
    hover = CSS.split("#music-orb:hover #music-cover {", 1)[1].split("}", 1)[0]
    assert "filter" not in hover
