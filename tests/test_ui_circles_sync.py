"""The page applies the chosen circles look itself, so a lost event cannot leave it stale."""

from __future__ import annotations

from pathlib import Path

JS = (Path(__file__).resolve().parent.parent / "friday" / "ui" / "app.js").read_text(
    encoding="utf-8"
)


def _render_settings_body() -> str:
    return JS.split("function renderSettings() {", 1)[1].split("\nfunction ", 1)[0]


def test_render_settings_applies_the_chosen_circles_look() -> None:
    body = _render_settings_body()
    assert "window.fridayCircles.use(settingsData.current.circles)" in body


def test_the_look_is_applied_before_the_options_are_drawn() -> None:
    body = _render_settings_body()
    assert body.index("fridayCircles.use") < body.index('renderOptions("opt-theme"')


def test_a_missing_circles_script_does_not_break_the_settings() -> None:
    assert "window.fridayCircles &&" in _render_settings_body()
