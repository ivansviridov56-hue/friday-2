"""Watches the Yandex Music session and tells the island panel about the track."""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from dataclasses import replace

from friday.lyrics_publisher import MusicSource
from friday.track_memory import TrackMemory
from friday.track_position import current_position
from friday.ui_events import TrackChanged, UiEventBus

log = logging.getLogger(__name__)

POLL_SECONDS = 1.0
RESEND_SECONDS = 5.0  # an unchanged track is repeated this often (the island may have started late)
SEEK_TOLERANCE = 1.5  # seconds the position may differ from the expected one before it is a seek
FAST_SECONDS = 0.15  # the pause between polls right after a command ...
FAST_FOR = 2.0  # ... for this long: Music applies a command with a small delay
GONE_AFTER = 2.0  # seconds without a track before it counts as gone (a track switch
# can leave Music empty for a moment)

NOTHING = TrackChanged("", "", False, 0.0, 0.0)


class TrackPublisher:
    """Publishes TrackChanged when the track, the pause state or the position jumps.

    When Music stops showing a track, the last one is published again as not live and
    stopped, so the panel never empties. With a `memory` it survives a restart."""

    def __init__(
        self,
        bus: UiEventBus,
        source: MusicSource,
        interval: float = POLL_SECONDS,
        clock: Callable[[], float] = time.time,
        memory: TrackMemory | None = None,
    ) -> None:
        self._bus = bus
        self._source = source
        self._interval = interval
        self._clock = clock
        self._last: TrackChanged | None = None
        self._last_at = 0.0
        self._memory = memory
        self._held = memory.load() if memory is not None else None
        self._held_at = 0.0
        self._gone_since: float | None = None
        self._failing = False
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._fast_until = 0.0
        self._thread: threading.Thread | None = None

    def poll_once(self) -> None:
        try:
            self._poll()
            self._failing = False
        except Exception:
            if not self._failing:
                log.exception("track polling failed")
            self._failing = True

    def refresh(self) -> None:
        """Something was just asked of the player: look now, and often for a while."""
        self._fast_until = self._clock() + FAST_FOR
        self._wake.set()

    def next_delay(self) -> float:
        if self._clock() < self._fast_until:
            return min(FAST_SECONDS, self._interval)
        return self._interval

    def _poll(self) -> None:
        now = self._clock()
        sample = self._source.sample()
        if sample is None or not sample.title:
            gone = self._without_track(now)
            if gone is None:
                return
            event = gone
        else:
            timeline = sample.timeline
            event = TrackChanged(
                sample.title,
                sample.artist,
                timeline.playing,
                current_position(timeline, now),
                max(0.0, timeline.duration),
            )
            self._remember(event, now)
        if self._same(event, now):
            return
        self._last, self._last_at = event, now
        self._bus.publish(event)

    def _remember(self, event: TrackChanged, now: float) -> None:
        self._held, self._held_at, self._gone_since = event, now, None
        if self._memory is not None:
            self._memory.save(event)

    def _without_track(self, now: float) -> TrackChanged | None:
        """What to publish when Music shows nothing; None = wait a little first."""
        held = self._held
        if held is None:
            return NOTHING
        if self._gone_since is None:
            self._gone_since = now
        if self._last is not None and self._last.live:
            if now - self._gone_since < GONE_AFTER:
                return None
        position = held.position
        if held.playing:  # it played on until it disappeared
            position += max(0.0, self._gone_since - self._held_at)
        if held.duration > 0.0:
            position = min(position, held.duration)
        return replace(held, playing=False, position=position, live=False)

    def _same(self, event: TrackChanged, now: float) -> bool:
        last = self._last
        if last is None:
            return False
        if (event.title, event.artist, event.playing, event.duration, event.live) != (
            last.title,
            last.artist,
            last.playing,
            last.duration,
            last.live,
        ):
            return False
        if now - self._last_at >= RESEND_SECONDS:
            return False
        expected = last.position + (now - self._last_at if last.playing else 0.0)
        return abs(event.position - expected) <= SEEK_TOLERANCE

    def start(self) -> None:
        self._thread = threading.Thread(
            target=self._run, name="track-publisher", daemon=True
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
