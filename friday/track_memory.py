"""The last track seen in Yandex Music, kept in data/ for the next run.

Personal data: the folder is git-ignored and titles are never logged.
"""

from __future__ import annotations

import json
import logging
import math
import os
from pathlib import Path

from friday.island_track import MAX_TRACK_CHARS
from friday.ui_events import TrackChanged

log = logging.getLogger(__name__)


def _seconds(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return 0.0
    return float(value) if math.isfinite(value) and 0.0 <= value <= 86400.0 else 0.0


class TrackMemory:
    def __init__(self, path: Path) -> None:
        self._path = path
        self._saved: dict[str, object] | None = None
        self._failing = False

    def load(self) -> TrackChanged | None:
        """The kept track, stopped and not live; None without a usable file."""
        try:
            raw = json.loads(self._path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None
        except (OSError, ValueError):
            log.warning("could not read %s, ignoring it", self._path.name)
            return None
        if not isinstance(raw, dict):
            return None
        title, artist = raw.get("title"), raw.get("artist")
        if not isinstance(title, str) or not title or not isinstance(artist, str):
            return None
        return TrackChanged(
            title[:MAX_TRACK_CHARS],
            artist[:MAX_TRACK_CHARS],
            False,
            _seconds(raw.get("position")),
            _seconds(raw.get("duration")),
            live=False,
        )

    def save(self, event: TrackChanged) -> None:
        values: dict[str, object] = {
            "title": event.title,
            "artist": event.artist,
            "position": round(event.position),
            "duration": round(event.duration),
        }
        if values == self._saved:
            return
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self._path.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(values, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, self._path)
        except OSError:
            if not self._failing:
                log.warning("the last track could not be saved")
            self._failing = True
            return
        self._saved, self._failing = values, False
