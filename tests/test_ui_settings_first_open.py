"""Settings overlay: the first opening must animate like the later ones.

The blur of the overlay is set up by the video card the first time it is drawn, which
swallowed the opening animation. The overlay is drawn once at 1 % after start (warm-up).
"""

from pathlib import Path

UI = Path(__file__).resolve().parent.parent / "friday" / "ui"
JS = (UI / "app.js").read_text(encoding="utf-8")
CSS = (UI / "styles.css").read_text(encoding="utf-8")


def _function_body(name: str) -> str:
    start = JS.index(f"function {name}(")
    return JS[start : JS.index("\n}\n", start)]


def _rule(selector: str) -> str:
    start = CSS.index("\n" + selector + " {")
    return CSS[start : CSS.index("}", start)]


def test_settings_are_prepared_when_the_page_is_ready() -> None:
    assert 'addEventListener("pywebviewready", prepareSettings)' in JS
    body = _function_body("prepareSettings")
    assert "get_settings" in body and "renderSettings()" in body


def test_warm_up_waits_for_the_theme_and_runs_once() -> None:
    assert "scheduleSettingsWarmUp();" in JS
    assert "dataset.theme" in _function_body("scheduleSettingsWarmUp")
    body = _function_body("warmUpSettings")
    assert "settingsWarmedUp" in body
    assert 'classList.add("warm")' in body and 'classList.remove("warm")' in body


def test_warm_up_panel_is_not_reachable_while_it_is_drawn() -> None:
    assert "settingsPanel.inert = true" in _function_body("warmUpSettings")
    assert "pointer-events: none" in _rule("#settings.warm") or "pointer-events: none" in CSS[
        CSS.index("#settings-backdrop.warm") :
    ]


def test_warm_up_is_drawn_but_almost_invisible() -> None:
    start = CSS.index("#settings-backdrop.warm, #settings.warm {")
    rule = CSS[start : CSS.index("}", start)]
    assert "visibility: visible" in rule
    assert "opacity: 0.01" in rule
    assert "transition: none" in rule


def test_warm_up_rule_comes_after_the_closed_rules() -> None:
    assert CSS.index("#settings.warm {") > CSS.index("#settings.closed {")
    assert CSS.index("#settings-backdrop.warm") > CSS.index("#settings-backdrop.closed {")


def test_opening_drops_the_warm_up_before_the_animation() -> None:
    body = _function_body("openSettings")
    assert body.index('classList.remove("warm")') < body.index('classList.remove("closed")')
    assert "will-change" not in CSS.split("#settings {", 1)[1].split("}", 1)[0]
