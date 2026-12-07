"""The accent colour of the cover reaches the music circle and its tooltip (stage 19e-2)."""

import io
from pathlib import Path

from PIL import Image

from friday.cover_publisher import CoverPublisher
from friday.ui_bridge import UiBridge
from friday.ui_events import CoverChanged, UiEventBus

UI = Path(__file__).resolve().parent.parent / "friday" / "ui"
HTML = (UI / "index.html").read_text(encoding="utf-8")
CSS = (UI / "styles.css").read_text(encoding="utf-8")
APP = (UI / "app.js").read_text(encoding="utf-8")
ORB = (UI / "music_orb.js").read_text(encoding="utf-8")
TINT = (UI / "cover_tint.js").read_text(encoding="utf-8")


def red_png() -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (32, 32), (220, 40, 30)).save(out, "PNG")
    return out.getvalue()


class Source:
    def key(self):
        return ("Song", "Artist")

    def cover(self):
        return red_png()


def test_publisher_sends_the_cover_colour_with_the_cover():
    bus, got = UiEventBus(), []
    bus.subscribe(got.append)
    CoverPublisher(bus, Source()).poll_once()
    event = next(e for e in got if isinstance(e, CoverChanged))
    assert event.color is not None
    r, g, b = event.color
    assert r > 180 and g < 130 and b < 130


def test_bridge_sends_the_colour_between_cover_and_track():
    scripts = []
    bridge = UiBridge(scripts.append)
    bridge.mark_ready()
    bridge.on_event(
        CoverChanged("data:image/png;base64,AAA", track=("Song", "Artist"), color=(220, 60, 40))
    )
    assert scripts == [
        'window.fridayUi.setCover("data:image/png;base64,AAA"); '
        'window.fridayUi.setCoverColor("220, 60, 40"); '
        'window.fridayUi.setOrbTrack("Song", "Artist")'
    ]


def test_bridge_sends_no_colour_call_when_there_is_none():
    scripts = []
    bridge = UiBridge(scripts.append)
    bridge.mark_ready()
    bridge.on_event(CoverChanged("data:image/png;base64,AAA"))
    assert scripts == ['window.fridayUi.setCover("data:image/png;base64,AAA")']


def test_page_loads_the_tint_script_before_the_orb_script_and_forwards_to_it():
    assert HTML.index('src="cover_tint.js"') < HTML.index('src="music_orb.js"')
    assert "window.fridayTint.set(rgb)" in APP


def test_hiding_the_circle_clears_the_colour():
    hide = ORB.split("orb.setAttribute(\"aria-hidden\", \"true\");", 1)[1]
    assert "window.fridayTint.clear()" in hide


def test_tint_script_accepts_only_plain_rgb_numbers_and_never_builds_html():
    assert r"/^(\d{1,3}), (\d{1,3}), (\d{1,3})$/" in TINT
    assert "> 255" in TINT
    assert "innerHTML" not in TINT


def test_first_colour_appears_at_once_and_later_ones_fade():
    assert "tint-instant" in TINT
    assert "#music-orb-wrap.tint-instant { transition: none; }" in CSS
    assert "transition: --cover-color" in CSS


def test_css_registers_the_colour_and_tints_tooltip_and_circle_without_blur():
    assert '@property --cover-color' in CSS
    assert "--tip-bg-cover" in CSS and "--tip-border-cover" in CSS
    tooltip = CSS.split("#music-tooltip {", 1)[1].split("}", 1)[0]
    assert "var(--tip-bg-cover, var(--tooltip-bg, var(--surface)))" in tooltip
    assert "backdrop-filter" not in tooltip
    assert "#music-orb-wrap.tinted #music-orb::before" in CSS


def test_reduced_motion_removes_the_colour_fade():
    tail = CSS.split("@media (prefers-reduced-motion: reduce)", 2)[-1]
    assert "#music-orb-wrap.tinted" in tail.split("}", 1)[0]
