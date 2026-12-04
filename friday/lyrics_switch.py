"""Runs the lyrics publisher only while lyrics are switched on in the settings."""

from __future__ import annotations

import threading
from collections.abc import Callable
from typing import Protocol

from friday.lyrics_music_source import SmtcMusicSource
from friday.lyrics_publisher import EMPTY_FRAME, LyricsPublisher
from friday.lyrics_source import LyricsSource
from friday.lyrics_view import mode_or_default
from friday.ui_events import LyricsModeChanged, UiEvent, UiEventBus


class Publisher(Protocol):
    def start(self) -> None: ...

    def close(self) -> None: ...


def build_publisher(bus: UiEventBus, token: str | None) -> LyricsPublisher:
    return LyricsPublisher(bus, SmtcMusicSource(), LyricsSource(token))


class LyricsSwitch:
    """While off there is no publisher, so no track is ever looked up."""

    def __init__(self, bus: UiEventBus, build: Callable[[], Publisher]) -> None:
        self._bus = bus
        self._build = build
        self._lock = threading.Lock()
        self._publisher: Publisher | None = None
        self._closed = False

    def start(self) -> None:
        self._bus.subscribe(self._on_event)

    def close(self) -> None:
        self._bus.unsubscribe(self._on_event)
        with self._lock:
            self._closed = True
            self._stop()

    def _on_event(self, event: UiEvent) -> None:
        if not isinstance(event, LyricsModeChanged):
            return
        with self._lock:
            if self._closed:
                return
            if mode_or_default(event.mode) == "off":
                if self._stop():
                    self._bus.publish(EMPTY_FRAME)  # the island forgets the old line
            elif self._publisher is None:
                publisher = self._build()
                publisher.start()
                self._publisher = publisher

    def _stop(self) -> bool:
        """Close the running publisher; the caller holds the lock."""
        publisher, self._publisher = self._publisher, None
        if publisher is None:
            return False
        publisher.close()
        return True
