"""Vinyl spin, pause-at-angle, off-thread cover swap and smooth transitions."""

from __future__ import annotations

from pathlib import Path

from friday.ui_bridge import UiBridge
from friday.ui_events import TrackChanged, UiEventBus

UI = Path(__file__).resolve().parent.parent / "friday" / "ui"
HTML = (UI / "index.html").read_text(encoding="utf-8")
CSS = (UI / "styles.css").read_text(encoding="utf-8")
JS = (UI / "app.js").read_text(encoding="utf-8")


def test_html_wraps_cover_in_spin_container() -> None:
    assert 'id="music-spin"' in HTML
    spin_block = HTML.split('id="music-spin"', 1)[1].split("</div>", 1)[0]
    assert 'id="music-cover"' in spin_block


def test_css_spins_vinyl_and_pauses_at_current_angle() -> None:
    assert "@keyframes music-vinyl-spin" in CSS
    spin = CSS.split("#music-spin {", 1)[1].split("}", 1)[0]
    assert "animation: music-vinyl-spin" in spin
    assert "linear infinite" in spin
    assert "animation-play-state: paused" in spin
    assert "#music-orb.playing:not(.hidden) #music-spin { animation-play-state: running; }" in CSS
    assert "#music-spin { animation: none; }" in CSS


def test_css_fades_cover_smoothly_and_uses_calm_orb_easing() -> None:
    assert "#music-cover.swapping { opacity: 0; }" in CSS
    orb_block = CSS.split("#music-orb {\n  will-change: transform;", 1)[1].split("}", 1)[0]
    assert "cubic-bezier(0.34, 1.56" not in orb_block
    assert "cubic-bezier(0.28, 0.12, 0.22, 1)" in orb_block
    assert "border-color 0.36s ease" in orb_block
    morph_chunk = CSS.split("@keyframes morph4", 1)[1].split("@keyframes breathe4", 1)[0]
    assert "border-radius" not in morph_chunk
    assert "rotate:" in morph_chunk


def test_js_predecodes_and_crossfades_cover_without_resetting_spin() -> None:
    assert "setMusicPlaying(playing)" in JS
    assert "swapCoverSmooth" in JS
    assert "loader.decode()" in JS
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
