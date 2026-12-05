"""Layout of the player inside the open island panel (layout A). Pure numbers, no Qt.

The eyes stay in the top strip (the height of the collapsed island); under them the
cover is on the left, and the title, the artist and the progress are on the right.
"""

from __future__ import annotations

from friday.island_track import TrackInfo

COVER_SIZE = 110  # px, a rounded square
COVER_RADIUS = 14  # px
COVER_PAD = 24  # px from the left edge of the panel
COVER_TOP = 72  # px from the top of the panel: the 34 px strip + 38 px, centred below it
TEXT_LEFT = COVER_PAD + COVER_SIZE + 20  # where the text column starts
TEXT_RIGHT = COVER_PAD  # px kept free at the right edge of the panel
TITLE_PX = 16
ARTIST_PX = 13
TIME_PX = 11
ARTIST_Y = 22  # px from the top of the text column (it is as tall as the cover)
BAR_Y = 50  # the buttons are under the times, see island_buttons.py
BAR_H = 3
TIME_Y = 58
ARTIST_ALPHA = 0.6  # the artist, the times and the bar track are dimmer than the title
TIME_ALPHA = 0.55
BAR_TRACK_ALPHA = 0.18
TEXT_FADE_OUT = 0.25  # s: same pace as the cover (fade out, then fade in)
TEXT_FADE_IN = 0.35


def content_alpha(panel_blend: float, player_blend: float) -> float:
    """Opacity of the player content: it shows in the second half of the opening, only
    while there is a track."""
    appear = min(max((panel_blend - 0.5) * 2.0, 0.0), 1.0)
    return appear * min(max(player_blend, 0.0), 1.0)


def format_clock(seconds: float) -> str:
    """`3:05`, or `1:02:03` from one hour; bad numbers read as 0:00."""
    if not seconds == seconds or seconds < 0:  # NaN or negative
        seconds = 0.0
    total = int(seconds)
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def progress_view(track: TrackInfo, position: float) -> tuple[float, str, str]:
    """(bar fill 0..1 or -1 without a known length, left time, right time or "").

    With an unknown length only the elapsed time is shown and there is no bar."""
    if track.duration <= 0.0:
        return -1.0, format_clock(position), ""
    fill = min(max(position / track.duration, 0.0), 1.0)
    return fill, format_clock(position), format_clock(track.duration)
