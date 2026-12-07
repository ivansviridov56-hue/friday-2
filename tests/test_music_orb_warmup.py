"""Music circle reveal, zero-gray cross-fade, and GPU-only dock glide."""

from __future__ import annotations

from pathlib import Path

UI = Path(__file__).resolve().parent.parent / "friday" / "ui"
JS = (UI / "music_orb.js").read_text(encoding="utf-8")
CSS = (UI / "styles.css").read_text(encoding="utf-8")


def test_cover_is_decoded_before_orb_becomes_visible() -> None:
    body = JS.split("setCover(image) {", 1)[1].split("setMusicPlaying(playing)", 1)[0]
    assert 'const appearing = orb.classList.contains("hidden")' in body
    assert "decodeImg(cover).then" in body
    assert body.index("decodeImg(cover)") < body.index('orb.classList.remove("hidden")')
    assert body.count("requestAnimationFrame") >= 2
    assert "warmUpOrbLayers" not in JS
    assert "cancelOrbWarmUp" not in JS


def test_orb_reveal_uses_gpu_translate_without_warmup_hacks() -> None:
    assert ".warmup" not in CSS
    assert "warm-orb" not in CSS
    assert "#dock:has(#music-orb.hidden) #composer" in CSS
    assert "translate: 28px 0;" in CSS
    wrap = CSS.split("\n#music-orb-wrap {", 1)[1].split("}", 1)[0]
    assert "width: 44px" in wrap
    hidden = CSS.split("#music-orb.hidden {", 1)[1].split("}", 1)[0]
    assert "width: 0" not in hidden
    assert "border-color" not in hidden


def test_click_press_has_smooth_active_and_pressed_feedback() -> None:
    assert "#music-orb:active:not(.hidden)" in CSS
    press_block = CSS.split("#music-orb:active:not(.hidden)", 1)[1].split("}", 1)[0]
    assert "transform: scale(0.93)" in press_block
    assert "transform 0.28s" in press_block
