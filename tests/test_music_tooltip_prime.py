"""The track tooltip is drawn once, almost invisibly, so its first real show does not stutter."""

from __future__ import annotations

import re
from pathlib import Path

UI = Path(__file__).resolve().parent.parent / "friday" / "ui"
JS = (UI / "music_orb.js").read_text(encoding="utf-8")
CSS = (UI / "styles.css").read_text(encoding="utf-8")


def _function_body(name: str) -> str:
    start = JS.index(f"function {name}(")
    return JS[start : JS.index("\n}\n", start)]


def test_prime_class_draws_tooltip_at_one_percent_without_transition():
    block = re.search(r"#music-tooltip\.tip-prime\s*\{([^}]*)\}", CSS)
    assert block, "missing #music-tooltip.tip-prime rule"
    rule = block.group(1)
    assert "opacity: 0.01" in rule
    assert "transition: none" in rule
    assert "translate3d(calc(-50% + var(--tip-shift)), 0, 0)" in rule


def test_prime_runs_once_after_a_delay_and_never_during_hover():
    body = _function_body("primeOrbTooltip")
    assert "tipPrimed" in body
    assert "setTimeout" in body
    assert 'classList.add("tip-prime")' in body
    assert 'classList.remove("tip-prime")' in body
    assert ":hover" in body and "has-track" in body
    assert "TIP_PRIME_DELAY_MS" in JS and "TIP_PRIME_HOLD_MS" in JS


def test_prime_is_requested_when_orb_appears_and_when_track_text_arrives():
    set_cover = JS[JS.index("setCover(image) {") : JS.index("setOrbTrack(title, artist) {")]
    assert "primeOrbTooltip()" in set_cover
    set_track = JS[JS.index("setOrbTrack(title, artist) {") : JS.index("setMusicPlaying(playing)")]
    assert "primeOrbTooltip()" in set_track
