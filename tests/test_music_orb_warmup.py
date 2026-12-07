"""Music circle reveal and click feedback: pre-decoded appear, no transition snap."""

from __future__ import annotations

from pathlib import Path

UI = Path(__file__).resolve().parent.parent / "friday" / "ui"
JS = (UI / "app.js").read_text(encoding="utf-8")
CSS = (UI / "styles.css").read_text(encoding="utf-8")


def test_cover_is_decoded_before_orb_becomes_visible() -> None:
    body = JS.split("setCover(image) {", 1)[1].split("setCirclesStyle", 1)[0]
    assert 'const appearing = orb.classList.contains("hidden")' in body
    assert "decodeCover(image).then" in body
    assert body.index("decodeCover(image)") < body.index('orb.classList.remove("hidden")')
    assert "requestAnimationFrame" in body
    assert "warmUpOrb" not in JS


def test_orb_does_not_snap_with_transition_none_or_squish_cover_on_appear() -> None:
    assert ".warmup" not in CSS
    wrap = CSS.split("\n#music-orb-wrap {", 1)[1].split("}", 1)[0]
    assert "width: 44px" in wrap
    assert "transition: width" in wrap
    hidden = CSS.split("#music-orb.hidden {", 1)[1].split("}", 1)[0]
    assert "width: 0" not in hidden


def test_click_press_has_fast_active_and_pressed_feedback() -> None:
    assert "#music-orb:active:not(.hidden)" in CSS
    press_block = CSS.split("#music-orb:active:not(.hidden)", 1)[1].split("}", 1)[0]
    assert "transform: scale(0.92)" in press_block
    assert "transition: transform 0.12s" in press_block
