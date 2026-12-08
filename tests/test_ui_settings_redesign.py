"""Tests for Stage 46 try-b settings redesign (centered overlay + category tabs)."""

from pathlib import Path

UI = Path(__file__).resolve().parent.parent / "friday" / "ui"


def _read(name: str) -> str:
    return (UI / name).read_text(encoding="utf-8")


def test_try_b_uses_centered_overlay_and_category_tabs() -> None:
    html = _read("index.html")
    css = _read("styles.css")
    js = _read("app.js")
    assert 'id="settings-backdrop"' in html
    assert html.count('class="nav-tab') == 5
    assert html.count('class="tab-pane') == 5
    assert "translate(-50%, -50%)" in css
    assert ".settings-nav" in css
    assert 'document.querySelectorAll(".nav-tab")' in js


def test_try_b_uses_switches_custom_sliders_and_theme_swatches() -> None:
    css = _read("styles.css")
    js = _read("app.js")
    assert ".switch-thumb" in css
    assert ".theme-swatch" in css
    assert "::-webkit-slider-thumb" in css
    assert "function renderSwitch(" in js
    assert "--p" in js
def test_settings_backdrop_does_not_blur_window_background() -> None:
    css = _read("styles.css")
    backdrop_rule = css.split("#settings-backdrop {", 1)[1].split("}", 1)[0]
    assert "backdrop-filter" not in backdrop_rule
