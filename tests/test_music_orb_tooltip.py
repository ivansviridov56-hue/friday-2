"""Stage 19b-2: tooltip with title and artist above the music circle."""

from __future__ import annotations

import logging
from pathlib import Path

from friday.ui_bridge import UiBridge
from friday.ui_events import CoverChanged

UI = Path(__file__).resolve().parent.parent / "friday" / "ui"
HTML = (UI / "index.html").read_text(encoding="utf-8")
CSS = (UI / "styles.css").read_text(encoding="utf-8")
JS = (UI / "app.js").read_text(encoding="utf-8")


def test_bridge_sends_track_to_orb_tooltip() -> None:
    scripts: list[str] = []
    bridge = UiBridge(scripts.append)
    bridge.mark_ready()
    bridge.on_event(CoverChanged("data:image/png;base64,AAA", track=("Midnight", "Artist")))
    assert len(scripts) == 1
    assert 'window.fridayUi.setCover("data:image/png;base64,AAA")' in scripts[0]
    assert 'window.fridayUi.setOrbTrack("Midnight", "Artist")' in scripts[0]


def test_bridge_queues_track_before_page_is_ready() -> None:
    scripts: list[str] = []
    bridge = UiBridge(scripts.append)
    bridge.on_event(CoverChanged("data:image/png;base64,AAA", track=("Track", "Singer")))
    assert scripts == []
    bridge.mark_ready()
    assert len(scripts) == 1
    assert 'window.fridayUi.setOrbTrack("Track", "Singer")' in scripts[0]


def test_bridge_never_logs_track_title_or_artist(caplog) -> None:
    bridge = UiBridge(lambda _script: None)
    bridge.mark_ready()
    with caplog.at_level(logging.DEBUG):
        bridge.on_event(
            CoverChanged("data:image/png;base64,AAA", track=("Secret Song", "Secret Band"))
        )
    assert "Secret Song" not in caplog.text
    assert "Secret Band" not in caplog.text


def test_html_has_tooltip_in_orb_wrapper() -> None:
    assert 'id="music-orb-wrap"' in HTML
    assert 'id="music-tooltip"' in HTML
    assert 'role="tooltip"' in HTML
    assert 'id="music-tooltip-title"' in HTML
    assert 'id="music-tooltip-artist"' in HTML
    orb = HTML.split('id="music-orb"', 1)[1].split(">", 1)[0]
    assert 'aria-describedby="music-tooltip"' in orb


def test_tooltip_is_positioned_above_the_orb_without_blur() -> None:
    wrap = CSS.split("\n#music-orb-wrap {", 1)[1].split("}", 1)[0]
    assert "justify-content: center" in wrap
    block = CSS.split("#music-tooltip {", 1)[1].split("}", 1)[0]
    assert "bottom: calc(100% +" in block
    assert "pointer-events: none" in block
    assert "backdrop-filter" not in block
    assert "will-change: opacity, transform" in block
    assert "var(--surface)" in block
    assert "var(--stroke)" in block
    assert "border-radius: 18px" in block
    assert "text-align: center" in block
    assert "contain: layout style" in block
    assert "translate:" not in block
    assert "transform: translate3d(0, 8px, 0)" in block
    assert "#music-orb:not(.hidden):is(:hover, :focus-visible) + #music-tooltip.has-track" in CSS
    assert "#music-orb-wrap:has(" not in CSS
    assert "#music-tooltip.has-track { opacity: 0.001; }" not in CSS
    prep_block = CSS.split("#music-tooltip.warm-tip-prep {", 1)[1].split("}", 1)[0]
    assert "opacity: 0.01" in prep_block
    assert "transition: none" in prep_block
    warm_block = CSS.split("#music-tooltip.warm-tip {", 1)[1].split("}", 1)[0]
    assert "opacity: 0.02" in warm_block
    assert "transform: translate3d(0, 0, 0)" in warm_block
    assert "text-overflow: ellipsis" in CSS
    assert "@media (prefers-reduced-motion: reduce)" in CSS
    reduced_tail = CSS.split("@media (prefers-reduced-motion: reduce)", 2)[-1]
    assert "#music-tooltip" in reduced_tail and "transition: none;" in reduced_tail
    assert "opacity: 0; backface-visibility: hidden" in block
    assert "; visibility: hidden" not in block


def test_js_updates_tooltip_safely_and_clears_when_hidden() -> None:
    assert "setOrbTrack(title, artist)" in JS
    assert "warmUpTooltip" in JS
    assert "cancelTooltipWarmUp" in JS
    body = JS.split("setOrbTrack(title, artist) {", 1)[1].split("setTheme", 1)[0]
    assert "textContent" in body
    assert "innerHTML" not in body
    assert 'classList.toggle("has-track"' in body
    assert "warmUpTooltip()" in body
    cover_body = JS.split("setCover(image) {", 1)[1].split("setCirclesStyle", 1)[0]
    assert 'tip.classList.remove("has-track")' in cover_body
