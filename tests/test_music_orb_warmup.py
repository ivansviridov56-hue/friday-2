"""Stage 19b-1e: the circle is warmed up while it fades in, so the first hover does not jerk."""

from __future__ import annotations

from pathlib import Path

UI = Path(__file__).resolve().parent.parent / "friday" / "ui"
JS = (UI / "app.js").read_text(encoding="utf-8")
CSS = (UI / "styles.css").read_text(encoding="utf-8")


def test_warm_up_runs_only_when_the_circle_appears() -> None:
    body = JS.split("setCover(image) {", 1)[1].split("setCirclesStyle", 1)[0]
    assert 'const appearing = orb.classList.contains("hidden")' in body
    assert "if (appearing)" in body and "warmUpOrb(orb)" in body


def test_warm_up_class_is_removed_after_two_frames() -> None:
    body = JS.split("function warmUpOrb(orb)", 1)[1].split("(function setupMusicOrb", 1)[0]
    assert 'classList.add("warmup")' in body
    assert body.count("requestAnimationFrame") == 2
    assert 'classList.remove("warmup")' in body


def test_warm_up_style_copies_the_hover_without_transitions() -> None:
    assert "#music-orb.warmup::after { opacity: 1; }" in CSS
    assert "#music-orb.warmup #music-cover { transform: scale(1.04); }" in CSS
    assert "#music-orb.warmup, #music-orb.warmup::after, #music-orb.warmup #music-cover { transition: none; }" in CSS
