"""Settings overlay: the first opening must animate like the later ones."""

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


def test_opening_waits_for_drawn_frames_before_the_animation_starts() -> None:
    body = _function_body("openSettings")
    assert "await afterFrames(2)" in body
    assert body.index("await afterFrames(2)") < body.index('classList.remove("closed")')


def test_opening_does_not_rebuild_the_page_after_the_frames() -> None:
    body = _function_body("openSettings")
    after = body[body.index("await afterFrames(2)") :]
    assert "renderSettings" not in after and "get_settings" not in after


def test_overlay_layers_are_promoted_in_advance() -> None:
    assert "will-change: transform, opacity" in _rule("#settings")
    assert "will-change: opacity" in _rule("#settings-backdrop")
    assert "requestAnimationFrame" in _function_body("afterFrames")
