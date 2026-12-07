"""Stage 19b-2: pure-GPU frosted-look track tooltip above the music circle."""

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


def test_html_has_tooltip_with_equalizer_in_orb_wrapper() -> None:
    assert 'id="music-orb-wrap"' in HTML
    assert 'id="music-tooltip"' in HTML
    assert 'role="tooltip"' in HTML
    assert 'class="tooltip-eq"' in HTML
    assert 'id="music-tooltip-text"' in HTML
    assert 'id="music-tooltip-title"' in HTML
    assert 'id="music-tooltip-artist"' in HTML
    orb = HTML.split('id="music-orb"', 1)[1].split(">", 1)[0]
    assert 'aria-describedby="music-tooltip"' in orb


def test_tooltip_uses_gpu_only_transitions_and_theme_tokens() -> None:
    block = CSS.split("#music-tooltip {", 1)[1].split("}", 1)[0]
    assert "bottom: calc(100% +" in block
    assert "pointer-events: none" in block
    assert "backdrop-filter" not in block
    assert "contain: layout style" in block
    assert "will-change: opacity, transform" in block
    assert "--tooltip-bg" in block
    assert "--tooltip-border" in block
    assert "--tip-shift" in block
    assert "#music-orb:not(.hidden):is(:hover, :focus-visible) + #music-tooltip.has-track" in CSS
    eq_anim = CSS.split("@keyframes tooltip-eq {", 1)[1].split("}\n", 1)[0]
    assert "scaleY" in eq_anim
    assert "height:" not in eq_anim
    assert "text-overflow: ellipsis" in CSS
    for theme in ("windows.css", "black.css", "win11.css"):
        theme_css = (UI / "themes" / theme).read_text(encoding="utf-8")
        assert "--tooltip-bg:" in theme_css
        assert "--tooltip-border:" in theme_css
        assert "--tooltip-accent:" in theme_css
    reduced_tail = CSS.split("@media (prefers-reduced-motion: reduce)", 2)[-1]
    assert "#music-tooltip" in reduced_tail and "transition: none;" in reduced_tail


def test_js_updates_tooltip_clamps_bounds_and_clears_when_hidden() -> None:
    assert "setOrbTrack(title, artist)" in JS
    assert "positionOrbTooltip" in JS
    assert "clearOrbTrack" in JS
    body = JS.split("setOrbTrack(title, artist) {", 1)[1].split("setTheme", 1)[0]
    assert "textContent" in body
    assert "innerHTML" not in body
    assert 'classList.toggle("has-track"' in body
    assert "positionOrbTooltip()" in body
    cover_body = JS.split("setCover(image) {", 1)[1].split("setCirclesStyle", 1)[0]
    assert "clearOrbTrack()" in cover_body
