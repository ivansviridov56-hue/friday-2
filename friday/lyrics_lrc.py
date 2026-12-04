"""Parser for synced lyrics in LRC format (pure logic, no I/O)."""

from __future__ import annotations

import re
from dataclasses import dataclass

_STAMP = re.compile(r"\[(\d{1,3}):(\d{2})(?:[.:](\d{1,3}))?\]")


@dataclass(frozen=True)
class LyricLine:
    """One lyric line: when it starts (seconds) and its text ("" = a gap)."""

    start: float
    text: str


def _seconds(minutes: str, seconds: str, fraction: str | None) -> float:
    value = int(minutes) * 60 + int(seconds)
    if fraction:
        value += int(fraction) / (10 ** len(fraction))
    return float(value)


def parse_lrc(raw: str) -> list[LyricLine]:
    """Parse LRC text into lines sorted by start time.

    Rows without a leading time stamp (metadata, plain text) are skipped,
    so plain lyrics without time codes give an empty list.
    """
    lines: list[LyricLine] = []
    for row in raw.splitlines():
        starts: list[float] = []
        pos = 0
        while True:
            match = _STAMP.match(row, pos)
            if match is None:
                break
            starts.append(_seconds(*match.groups()))
            pos = match.end()
        if not starts:
            continue
        text = row[pos:].strip()
        lines.extend(LyricLine(start, text) for start in starts)
    lines.sort(key=lambda line: line.start)
    return lines
