"""Which lyric line is current at a given track position (pure logic, no I/O)."""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Iterable
from dataclasses import dataclass

from friday.lyrics_lrc import LyricLine

# Lines appear this many seconds earlier than the raw position says
# (a positive value compensates a late display); tuned live.
LYRICS_LEAD_S = 0.0
# A line that has been shown longer than this fades (long instrumental parts).
MAX_LINE_HOLD_S = 10.0


@dataclass(frozen=True)
class LyricFrame:
    """What the island shows now.

    index is the number of the current line (-1 before the first one),
    current and next are texts ("" = nothing to show), elapsed is the time
    in seconds since the current line started.
    """

    index: int
    current: str
    next: str
    elapsed: float


EMPTY_FRAME = LyricFrame(-1, "", "", 0.0)


class LyricsTimeline:
    """Lines sorted by start time (as parse_lrc gives them) and a position lookup."""

    def __init__(
        self,
        lines: Iterable[LyricLine],
        lead: float = LYRICS_LEAD_S,
        max_hold: float = MAX_LINE_HOLD_S,
    ) -> None:
        self._lines = tuple(lines)
        self._starts = [line.start for line in self._lines]
        self._lead = lead
        self._max_hold = max_hold

    def frame(self, position: float) -> LyricFrame:
        if not self._lines:
            return EMPTY_FRAME
        at = position + self._lead
        index = bisect_right(self._starts, at) - 1
        if index < 0:
            return LyricFrame(-1, "", self._lines[0].text, 0.0)
        line = self._lines[index]
        elapsed = at - line.start
        following = self._lines[index + 1].text if index + 1 < len(self._lines) else ""
        current = line.text if elapsed <= self._max_hold else ""
        return LyricFrame(index, current, following, elapsed)
