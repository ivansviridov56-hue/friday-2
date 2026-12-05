"""Makes the panel change the title and the cover together. Pure logic, no Qt.

The track and its cover arrive separately. A new track is held back until a cover tagged
for it is here, but no longer than `WAIT_SECONDS`; then it is shown without one (the
cover can still come later). The tag is a short hash, so the cover line holds no titles.
"""

from __future__ import annotations

import hashlib

from friday.island_track import MAX_TRACK_CHARS, NO_TRACK, TrackInfo

WAIT_SECONDS = 1.5
MAX_TAG_CHARS = 16


def track_tag(title: str, artist: str) -> str:
    """The same for the track line and the cover of one track; "" without a title."""
    if not title:
        return ""
    text = f"{title[:MAX_TRACK_CHARS]}\n{artist[:MAX_TRACK_CHARS]}"
    return hashlib.sha1(text.encode("utf-8", "replace")).hexdigest()[:12]


def _tag(track: TrackInfo) -> str:
    return track_tag(track.title, track.artist)


class TrackSwap:
    """What the panel shows: `track` (received at `received_at`) and `cover`."""

    def __init__(self) -> None:
        self.track: TrackInfo = NO_TRACK
        self.received_at = 0.0
        self.cover = ""
        self._pending: TrackInfo | None = None
        self._pending_at = 0.0
        self._deadline = 0.0
        self._early: tuple[str, str] | None = None  # (cover, tag) ahead of its track

    def set_track(self, track: TrackInfo, now: float) -> None:
        new = _tag(track)
        if not track.present or not self.track.present or new == _tag(self.track):
            changed = new != _tag(self.track)
            self.track, self.received_at, self._pending = track, now, None
            if changed:
                self._take_early(new)
            return
        if self._pending is None or _tag(self._pending) != new:
            self._deadline = now + WAIT_SECONDS
        self._pending, self._pending_at = track, now
        if self._early is not None and self._early[1] == new:
            self._commit()

    def set_cover(self, cover: str, tag: str) -> None:
        """`cover` "" = none. Without a tag it is shown at once."""
        if not tag:
            self.cover, self._early = cover, None
        elif self._pending is not None and tag == _tag(self._pending):
            if cover:  # "no cover" may only mean "not there yet": wait for the deadline
                self._early = (cover, tag)
                self._commit()
        elif tag == _tag(self.track):
            self.cover = cover
        else:
            self._early = (cover, tag)

    def tick(self, now: float) -> None:
        if self._pending is not None and now >= self._deadline:
            self._commit()

    def _commit(self) -> None:
        assert self._pending is not None
        self.track, self.received_at = self._pending, self._pending_at
        self._pending = None
        if not self._take_early(_tag(self.track)):
            self.cover = ""  # the old cover must not stand next to the new title

    def _take_early(self, tag: str) -> bool:
        if self._early is None or self._early[1] != tag:
            return False
        self.cover, self._early = self._early[0], None
        return True
