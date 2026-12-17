"""Speech-synchronized answer text, word fades and layout for the island."""
from __future__ import annotations

from typing import Callable

from friday.island_logic import (
    ease_width,
    scroll_for,
    target_body_width,
    visible_lines_height,
)
from friday.text_reveal import progress_at, reveal_end
from friday.word_fade import Span, add_span, build_markup, live_spans

Measure = Callable[[str], tuple[float, float]]

CAP_W = 150
EXP_W = 440
TEXT_LEFT = 40
TEXT_RIGHT = 18
MAX_LINES = 2
WRAP_W = EXP_W - TEXT_LEFT - TEXT_RIGHT
WIDTH_EASE_RATE = 14.0
SCROLL_EASE_RATE = 10.0


class IslandAnswer:
    """Own the answer until the island finishes collapsing."""

    def __init__(self, measure: Measure, line_height: float) -> None:
        self._measure = measure
        self._line_h = float(line_height)
        self.reset()

    def reset(self) -> None:
        self.text = ""
        self.revealing = False
        self._shown = self._base = 0
        self._active: tuple[int, int, float, float] | None = None
        self._spans: list[Span] = []
        self._measured = ""
        self._plain_text = ""
        self._plain_markup = ""
        self.width = self._target_w = float(CAP_W)
        self.lines_h = self._target_lines_h = self._line_h
        self.scroll = self._target_scroll = 0.0

    @property
    def visible_text(self) -> str:
        return self.text[:self._shown] if self.revealing else self.text

    def markup(self, now: float, color_at: Callable[[float], str]) -> str:
        text = self.visible_text
        # Once the fade ends, markup has no time or theme dependence.
        if not self._spans and self._plain_text == text:
            return self._plain_markup
        markup = build_markup(text, self._spans, now, color_at)
        if not self._spans:
            self._plain_markup = markup
            self._plain_text = text
        return markup

    def show(self, text: str) -> None:
        self.reset()
        self.text = text
        self._update_targets()
        self.width = self._target_w
        self.lines_h = self._target_lines_h
        self.scroll = self._target_scroll

    def start(self, text: str) -> None:
        self.reset()
        self.text = text
        self.revealing = True

    def update_text(self, text: str) -> None:
        self.text = text
        limit = len(text)
        self._shown = min(self._shown, limit)
        self._base = min(self._base, limit)
        if self._active is not None:
            start, end, seconds, t0 = self._active
            self._active = (min(start, limit), min(end, limit), seconds, t0)

    def chunk(self, start: int, end: int, seconds: float, now: float) -> None:
        if self._active is not None:
            self._base = max(self._base, self._active[1])
        self._base = max(self._base, min(start, len(self.text)))
        self._active = (start, end, seconds, now)
        self._update_reveal(now)

    def finish(self, now: float) -> None:
        self.revealing = False
        self._active = None
        self._spans = add_span(self._spans, self._shown, len(self.text), now)
        self._shown = len(self.text)

    def tick(self, dt: float, now: float) -> None:
        if self.revealing:
            self._update_reveal(now)
        if self._spans:
            self._spans = live_spans(self._spans, now)
        self._update_targets()
        if (self.width == self._target_w and self.lines_h == self._target_lines_h
                and self.scroll == self._target_scroll):
            return
        self.width = ease_width(self.width, self._target_w, dt, WIDTH_EASE_RATE)
        self.lines_h = ease_width(
            self.lines_h, self._target_lines_h, dt, WIDTH_EASE_RATE
        )
        self.scroll = ease_width(self.scroll, self._target_scroll, dt, SCROLL_EASE_RATE)

    def _update_reveal(self, now: float) -> None:
        shown = self._base
        if self._active is not None:
            start, end, seconds, t0 = self._active
            progress = progress_at(now - t0, seconds)
            shown = max(shown, reveal_end(self.text, start, end, progress))
        if shown > self._shown:
            self._spans = add_span(self._spans, self._shown, shown, now)
        self._shown = shown

    def _update_targets(self) -> None:
        text = self.visible_text
        if text == self._measured:
            return
        width, height = self._measure(text) if text else (0.0, 0.0)
        self._measured = text
        self._target_w = target_body_width(width, CAP_W, EXP_W, TEXT_LEFT, TEXT_RIGHT)
        self._target_lines_h = max(
            self._line_h, visible_lines_height(height, self._line_h, MAX_LINES)
        )
        self._target_scroll = scroll_for(height, self._line_h, MAX_LINES)
