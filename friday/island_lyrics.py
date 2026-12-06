"""Size, visibility and row positions of the island while lyrics are shown. No Qt here.

Text is measured by a callable given from outside: measure(text) -> (width, height)
of the text wrapped at LYRIC_WRAP_W. The line change itself lives in LyricsView.
"""

from __future__ import annotations

import math
from typing import Callable

from friday.island_logic import ease_width, smoothstep, step_toward, target_body_width
from friday.lyrics_view import LyricRow, LyricsView

Measure = Callable[[str], tuple[float, float]]

MIN_W = 150  # the collapsed island body (CAP_W)
LYRIC_MAX_W = 640  # the widest the body gets for a lyric line
LYRIC_TEXT_LEFT = 50  # room for the icon on the left
LYRIC_TEXT_RIGHT = 18
LYRIC_ICON_X = 26  # icon centre, from the left edge of the body
LYRIC_WRAP_W = LYRIC_MAX_W - LYRIC_TEXT_LEFT - LYRIC_TEXT_RIGHT
LYRIC_EYE_SCALE = 0.75
LINE_ROWS = 2  # one lyric line wraps to two rows at most
PAD_V = 9
SHOW_SECONDS = 0.45
SIZE_EASE_RATE = 14.0
WIDTH_SLACK = 2.0  # spare pixels, so rounding never wraps a line that fits


class IslandLyrics:
    def __init__(self, measure: Measure, line_height: float) -> None:
        if line_height <= 0:
            raise ValueError("line_height must be positive")
        self._measure = measure
        self._line_h = float(line_height)
        self._view = LyricsView()
        self._p = 0.0
        self._want = False
        self._current = ""
        self._next = ""
        self._next_h = self._line_h
        self._width = self._target_w = float(MIN_W)
        self._first_h = self._target_first_h = self._line_h
        self._content_h = self._target_content_h = self._line_h

    @property
    def mode(self) -> str:
        return self._view.mode

    @property
    def blend(self) -> float:
        """0 = the island as usual, 1 = fully in the lyric layout."""
        return smoothstep(self._p)

    @property
    def active(self) -> bool:
        return self._want or self._p > 0.0

    @property
    def has_text(self) -> bool:
        return self._view.has_text

    @property
    def content_h(self) -> float:
        return self._content_h

    @property
    def icon_scale(self) -> float:
        return 1.0 + (LYRIC_EYE_SCALE - 1.0) * self.blend

    @property
    def text_alpha(self) -> float:
        return min(1.0, max(0.0, (self.blend - 0.5) * 2))

    def body_w(self, base: float) -> float:
        return base + (self._width - base) * self.blend

    def body_h(self, base: float) -> float:
        wanted = max(base, self._content_h + 2 * PAD_V)
        return base + (wanted - base) * self.blend

    @property
    def rows(self) -> tuple[LyricRow, ...]:
        """Rows to draw; unlike in LyricsView, y is in pixels from the top of the text."""
        return tuple(
            LyricRow(row.text, self._pixel_y(row.y), row.alpha)
            for row in self._view.rows
        )

    def set_mode(self, mode: object) -> None:
        self._view.set_mode(mode)
        self._update_targets()

    def set_frame(self, index: int, current: str, next_line: str) -> None:
        self._view.set_frame(index, current, next_line)
        self._current = current
        self._next = next_line
        self._update_targets()

    def tick(self, dt: float, idle: bool) -> None:
        """`idle` is False while she listens, thinks, speaks or shows an answer."""
        self._view.tick(dt)
        self._want = idle and self._view.has_text
        self._p = step_toward(self._p, 1.0 if self._want else 0.0, dt, SHOW_SECONDS)
        self._width = ease_width(self._width, self._target_w, dt, SIZE_EASE_RATE)
        self._first_h = ease_width(
            self._first_h, self._target_first_h, dt, SIZE_EASE_RATE
        )
        self._content_h = ease_width(
            self._content_h, self._target_content_h, dt, SIZE_EASE_RATE
        )

    def _pixel_y(self, y: float) -> float:
        if y <= 1.0:
            return y * self._first_h
        return self._first_h + (y - 1.0) * self._next_h

    def _line_size(self, text: str) -> tuple[float, float]:
        width, height = self._measure(text)
        return width, min(max(height, self._line_h), LINE_ROWS * self._line_h)

    def _update_targets(self) -> None:
        if not self._current:
            return  # the old line is leaving: keep the size until the island collapses
        width, first_h = self._line_size(self._current)
        content_h = first_h
        self._next_h = self._line_h
        if self._view.mode == "two" and self._next:
            next_w, self._next_h = self._line_size(self._next)
            width = max(width, next_w)
            content_h += self._next_h
        self._target_w = target_body_width(
            math.ceil(width) + WIDTH_SLACK,
            MIN_W,
            LYRIC_MAX_W,
            LYRIC_TEXT_LEFT,
            LYRIC_TEXT_RIGHT,
        )
        self._target_first_h = first_h
        self._target_content_h = content_h
        if self._p == 0.0:  # not on screen yet: open straight to the final size
            self._width = self._target_w
            self._first_h = first_h
            self._content_h = content_h
