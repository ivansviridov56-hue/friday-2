"""Long title or artist in the music tooltip slides to its end and back (stage 19e-1)."""

import re
from pathlib import Path

UI = Path(__file__).resolve().parent.parent / "friday" / "ui"
HTML = (UI / "index.html").read_text(encoding="utf-8")
CSS = (UI / "styles.css").read_text(encoding="utf-8")
MARQUEE = (UI / "tip_marquee.js").read_text(encoding="utf-8")
ORB = (UI / "music_orb.js").read_text(encoding="utf-8")


def test_each_tooltip_line_sits_in_its_own_clip_box() -> None:
    assert '<div class="tip-line"><span id="music-tooltip-title"></span></div>' in HTML
    assert '<div class="tip-line"><span id="music-tooltip-artist"></span></div>' in HTML


def test_marquee_script_loads_before_the_orb_script() -> None:
    assert HTML.index('src="tip_marquee.js"') < HTML.index('src="music_orb.js"')


def test_orb_calls_the_marquee_after_positioning_the_tooltip() -> None:
    body = ORB.split("function positionOrbTooltip()", 1)[1].split("\n}\n", 1)[0]
    assert "updateTipMarquee(tip)" in body
    assert "function updateTipMarquee" not in ORB


def test_marquee_sets_only_class_and_two_variables() -> None:
    assert 'classList.toggle("marquee"' in MARQUEE
    assert '"--marq-shift"' in MARQUEE and '"--marq-dur"' in MARQUEE
    assert "innerHTML" not in MARQUEE
    assert "requestAnimationFrame" not in MARQUEE  # CSS does the moving


def test_marquee_does_not_rewrite_styles_when_nothing_changed() -> None:
    assert "dataset.overflow" in MARQUEE


def test_marquee_moves_only_on_hover_and_not_with_reduced_motion() -> None:
    block = CSS.split("@media (prefers-reduced-motion: no-preference) {", 1)[1].split("\n}\n", 1)[0]
    assert "#music-orb:not(.hidden):is(:hover, :focus-visible) + #music-tooltip.has-track" in block
    assert "animation: tip-marquee" in block
    assert "animation: tip-marquee" not in CSS.replace(block, "")


def test_marquee_keyframes_move_with_the_shift_variable_on_the_gpu() -> None:
    frames = CSS.split("@keyframes tip-marquee {", 1)[1].split("\n}\n", 1)[0]
    assert "translate3d(var(--marq-shift, 0px), 0, 0)" in frames
    assert not re.search(r"\b(left|margin|text-indent)\b", frames)


def test_empty_line_hides_its_box() -> None:
    assert ".tip-line:has(> :empty) { display: none; }" in CSS
