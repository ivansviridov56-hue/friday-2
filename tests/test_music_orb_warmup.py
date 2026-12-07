"""Music circle reveal and click feedback: pre-decoded appear and GPU-only dock glide."""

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
    assert body.count("requestAnimationFrame") >= 2
    assert "warmUpOrbLayers" in JS
    assert "cancelOrbWarmUp" in JS
    assert "scheduleLateOrbWarmUp" not in JS


def test_orb_reveal_uses_gpu_translate_without_layout_reflow_or_snap() -> None:
    assert ".warmup" not in CSS
    assert "warm-orb-prep" not in CSS
    assert "#music-orb.warm-orb::after { opacity: 0.005; }" in CSS
    orb_section = CSS.split("/* The circle is a button:", 1)[1].split("#music-orb-wrap {", 1)[0]
    assert "rgba(6, 198, 212" not in orb_section
    assert "music-tooltip" not in CSS
    assert "#dock:has(#music-orb.hidden) #composer" in CSS
    assert "translate: 28px 0;" in CSS
    wrap = CSS.split("\n#music-orb-wrap {", 1)[1].split("}", 1)[0]
    assert "width: 44px" in wrap
    hidden = CSS.split("#music-orb.hidden {", 1)[1].split("}", 1)[0]
    assert "width: 0" not in hidden
    assert "border-color" not in hidden


def test_click_press_has_fast_active_and_pressed_feedback() -> None:
    assert "#music-orb:active:not(.hidden)" in CSS
    press_block = CSS.split("#music-orb:active:not(.hidden)", 1)[1].split("}", 1)[0]
    assert "transform: scale(0.93)" in press_block
    assert "transform 0.24s" in press_block
    assert "border-color" not in press_block
