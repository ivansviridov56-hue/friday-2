"""Watches the Yandex Music session and sends the current cover to the window."""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from typing import Protocol

from friday.cover_data import to_data_url
from friday.ui_events import CoverChanged, TrackChanged, UiEventBus

log = logging.getLogger(__name__)

POLL_SECONDS = 2.0
FAST_SECONDS = 0.2  # the pause between polls right after a track change ...
FAST_FOR = 2.0  # ... for this long; the cover is also re-read then, it may lag behind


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
        self._wake = threading.Event()
        self._last_key: tuple[str, str] | None = None
        self._last_url: str | None = None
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
        self._fast_until = self._clock() + FAST_FOR
        self._wake.set()

    def next_delay(self) -> float:
        if self._clock() < self._fast_until:
            return min(FAST_SECONDS, self._interval)
        return self._interval

    def _poll(self) -> None:
        key = self._source.key()
        same = key == self._last_key
        fresh = self._clock() < self._fast_until
        if same and (key is None or (self._last_url is not None and not fresh)):
            return
        url = to_data_url(self._source.cover()) if key is not None else None
        if same and (url == self._last_url or url is None):
            return
        self._last_key, self._last_url = key, url
        self._bus.publish(CoverChanged(url, idle=key is None, track=key))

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
