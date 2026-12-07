"""Vinyl spin, pause-at-angle, zero-gray cross-fade and smooth transitions."""

from __future__ import annotations

from pathlib import Path

from friday.ui_bridge import UiBridge
from friday.ui_events import TrackChanged, UiEventBus

UI = Path(__file__).resolve().parent.parent / "friday" / "ui"
HTML = (UI / "index.html").read_text(encoding="utf-8")
CSS = (UI / "styles.css").read_text(encoding="utf-8")
JS = (UI / "music_orb.js").read_text(encoding="utf-8")


def test_html_wraps_stacked_covers_in_spin_container() -> None:
    assert 'id="music-spin"' in HTML
    spin_block = HTML.split('id="music-spin"', 1)[1].split("</div>", 1)[0]
    assert 'id="music-cover"' in spin_block
    assert 'id="music-cover-next"' in spin_block


def test_css_spins_vinyl_and_pauses_at_current_angle() -> None:
    assert "@keyframes music-vinyl-spin" in CSS
    spin = CSS.split("#music-spin {", 1)[1].split("}", 1)[0]
    assert "animation: music-vinyl-spin" in spin
    assert "linear infinite" in spin
    assert "animation-play-state: paused" in spin
    assert "#music-orb.playing:not(.hidden) #music-spin { animation-play-state: running; }" in CSS
    assert "#music-spin" in CSS.split("@media (prefers-reduced-motion: reduce)", 2)[-1]


def test_css_crossfades_next_cover_over_opaque_base_cover() -> None:
    base = CSS.split("#music-cover {\n", 1)[1].split("}", 1)[0]
    assert "opacity: 1;" in base
    assert "#music-cover.swapping" not in CSS
    nxt = CSS.rsplit("#music-cover-next {\n", 1)[1].split("}", 1)[0]
    assert "opacity: 0;" in nxt
    assert "transition: opacity" in nxt
    assert "#music-cover-next.visible { opacity: 1; }" in CSS
    assert "#music-cover-next.instant { transition: none; }" in CSS
    morph_chunk = CSS.split("@keyframes morph4", 1)[1].split("@keyframes breathe4", 1)[0]
    assert "border-radius" not in morph_chunk
    assert "rotate:" in morph_chunk


def test_js_predecodes_and_crossfades_cover_without_resetting_spin() -> None:
    assert "setMusicPlaying(playing)" in JS
    assert "swapCoverSmooth" in JS
    assert "decodeImg" in JS
    assert "resetNextCover" in JS
    assert 'classList.toggle("playing"' in JS


def test_non_live_track_stops_vinyl_spin() -> None:
    scripts: list[str] = []
    bridge = UiBridge(scripts.append)
    bridge.mark_ready()
    bridge.on_event(TrackChanged("Song", "Artist", True, 1.0, 100.0, live=True))
    bridge.on_event(TrackChanged("Song", "Artist", True, 2.0, 100.0, live=False))
    assert scripts == [
        "window.fridayUi.setMusicPlaying(true)",
        "window.fridayUi.setMusicPlaying(false)",
    ]


def test_bus_replays_latest_track_playing_state_to_late_subscriber() -> None:
    bus = UiEventBus()
    bus.publish(TrackChanged("Song", "Artist", True, 5.0, 100.0, live=True))
    got = []
    bus.subscribe(got.append)
    assert len(got) == 1
    assert isinstance(got[0], TrackChanged) and got[0].playing is True
