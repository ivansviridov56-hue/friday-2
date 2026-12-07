"""Watches the Yandex Music session and sends the current cover to the window."""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from typing import Protocol

from friday.cover_color import dominant_color
from friday.cover_data import to_data_url
from friday.ui_events import CoverChanged, TrackChanged, UiEventBus

log = logging.getLogger(__name__)

POLL_SECONDS = 2.0
FAST_SECONDS = 0.2  # the pause between polls right after a track change ...
FAST_FOR = 2.0  # ... for this long; the cover is also re-read then, it may lag behind
SEARCH_SECONDS = 0.5  # while a track still has no cover (slow network) ...
SEARCH_FOR = 10.0  # ... look this often, for this long after the track change
HOLD_SECONDS = 1.5  # a new track whose cover is missing or the old one waits this long
GONE_AFTER = 2.0  # seconds without a track before hiding (prev/next switches blip briefly)


class CoverSource(Protocol):
    def key(self) -> tuple[str, str] | None:
        """(title, artist) of the current track, None if Music is closed or idle."""

    def cover(self) -> bytes | None:
        """Raw image bytes of the current cover, None if there is none."""


class CoverPublisher:
    """Publishes CoverChanged when the track changes or Music goes away. Subscribed to
    the bus (`on_event`), it looks at once when a new track is announced."""

    def __init__(
        self,
        bus: UiEventBus,
        source: CoverSource,
        interval: float = POLL_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._bus = bus
        self._source = source
        self._interval = interval
        self._clock = clock
        self._seen: tuple[str, str] | None = None
        self._fast_until = 0.0
        self._search_until = 0.0
        self._wake = threading.Event()
        self._last_key: tuple[str, str] | None = None
        self._last_url: str | None = None
        self._hold_key: tuple[str, str] | None = None
        self._hold_since = 0.0
        self._gone_since: float | None = None
        self._failing = False
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def poll_once(self) -> None:
        try:
            self._poll()
            self._failing = False
        except Exception:
            if not self._failing:
                log.exception("cover polling failed")
            self._failing = True

    def on_event(self, event: object) -> None:
        if isinstance(event, TrackChanged) and event.live:
            track = (event.title, event.artist)
            if track != self._seen:
                self._seen = track
                self.refresh()

    def refresh(self) -> None:
        """Look now, and often for a while."""
        now = self._clock()
        self._fast_until = now + FAST_FOR
        self._search_until = now + SEARCH_FOR
        self._wake.set()

    def next_delay(self) -> float:
        if self._gone_since is not None or self._clock() < self._fast_until:
            return min(FAST_SECONDS, self._interval)
        if (
            self._last_key is not None
            and self._last_url is None
            and self._clock() < self._search_until
        ):
            return min(SEARCH_SECONDS, self._interval)
        return self._interval

    def _poll(self) -> None:
        key = self._source.key()
        now = self._clock()
        if key is None:
            if self._last_key is None:
                self._gone_since = None
                return
            if self._last_url is not None:
                if self._gone_since is None:
                    self._gone_since = now
                if now - self._gone_since < GONE_AFTER:
                    return
            self._gone_since = None
            self._hold_key = None
            self._last_key, self._last_url = None, None
            self._bus.publish(CoverChanged(None, idle=True, track=None))
            return
        self._gone_since = None
        same = key == self._last_key
        fresh = now < self._fast_until
        if same and self._last_url is not None and not fresh:
            return
        raw = self._source.cover()
        url = to_data_url(raw)
        if same and (url == self._last_url or url is None):
            return
        if not same and self._holding(key, url):
            return
        self._hold_key = None
        self._last_key, self._last_url = key, url
        color = dominant_color(raw) if url is not None else None
        self._bus.publish(CoverChanged(url, idle=False, track=key, color=color))

    def _holding(self, key: tuple[str, str] | None, url: str | None) -> bool:
        """Music reports a new title a moment before its picture: a missing or unchanged
        cover of a new track is held back for HOLD_SECONDS, then shown anyway (tracks of
        one album do share a cover)."""
        if key is None or self._last_key is None:
            return False
        if url is not None and url != self._last_url:
            return False
        now = self._clock()
        if self._hold_key != key:
            self._hold_key, self._hold_since = key, now
            self._fast_until = max(self._fast_until, now + FAST_FOR)
        return now - self._hold_since < HOLD_SECONDS

    def start(self) -> None:
        self._thread = threading.Thread(
            target=self._run, name="cover-publisher", daemon=True
        )
        self._thread.start()

    def close(self) -> None:
        self._stop.set()
        self._wake.set()
        if self._thread is not None:
            self._thread.join(timeout=3.0)

    def _run(self) -> None:
        self.poll_once()
        while not self._stop.is_set():
            self._wake.wait(self.next_delay())
            self._wake.clear()
            if not self._stop.is_set():
                self.poll_once()
