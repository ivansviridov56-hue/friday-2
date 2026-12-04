"""Publishes the lyric line of the playing Yandex Music track to the UI.

Two rhythms: the music session is read once a second (title, artist and a
timeline snapshot), the line is worked out from the snapshot ten times a
second. Lyrics are fetched in a background thread. Texts live in memory only
and are never logged.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from friday.lyrics_source import LyricsResult, LyricsStatus
from friday.lyrics_timeline import LyricsTimeline
from friday.track_position import TimelineSnapshot, current_position
from friday.ui_events import LyricsFrameChanged, UiEventBus

log = logging.getLogger(__name__)

TICK_SECONDS = 0.1
REFRESH_SECONDS = 1.0
PAUSE_HOLD_S = 3.0  # on pause the line stays this long, then fades
INTRO_SECONDS = 4.0  # "artist - title" for a track without lyrics
INTRO_MAX_POSITION_S = 20.0  # no intro when the track is already this far in

EMPTY_FRAME = LyricsFrameChanged(-1, "", "")


@dataclass(frozen=True)
class MusicSample:
    title: str
    artist: str
    timeline: TimelineSnapshot


class MusicSource(Protocol):
    def sample(self) -> MusicSample | None:
        """The playing track, None if Music is closed or idle."""


class LyricsLoader(Protocol):
    def find(self, title: str, artist: str = "") -> LyricsResult: ...


Spawn = Callable[[Callable[[], None]], None]


def _spawn_thread(job: Callable[[], None]) -> None:
    threading.Thread(target=job, name="lyrics-loader", daemon=True).start()


class LyricsPublisher:
    def __init__(
        self,
        bus: UiEventBus,
        music: MusicSource,
        lyrics: LyricsLoader,
        *,
        clock: Callable[[], float] = time.time,
        spawn: Spawn = _spawn_thread,
        tick_seconds: float = TICK_SECONDS,
        refresh_seconds: float = REFRESH_SECONDS,
    ) -> None:
        self._bus = bus
        self._music = music
        self._lyrics = lyrics
        self._clock = clock
        self._spawn = spawn
        self._tick_s = tick_seconds
        self._refresh_s = refresh_seconds
        self._lock = threading.RLock()
        self._sample: MusicSample | None = None
        self._key: tuple[str, str] | None = None
        self._timeline: LyricsTimeline | None = None
        self._loaded = False
        self._intro_text = ""
        self._intro_until: float | None = None
        self._paused_since: float | None = None
        self._last: LyricsFrameChanged | None = None
        self._failing = False
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def refresh(self) -> None:
        """Read the music session; on a new track start loading its lyrics."""
        try:
            sample = self._music.sample()
        except Exception as error:
            if not self._failing:
                log.warning("lyrics music polling failed: %s", type(error).__name__)
            self._failing = True
            return
        self._failing = False
        with self._lock:
            self._sample = sample
            key = None if sample is None else (sample.title, sample.artist)
            if key == self._key:
                return
            self._key = key
            self._timeline = None
            self._loaded = False
            self._paused_since = None
            self._intro_until = None
            if key is not None:
                self._spawn(lambda: self._load(key))

    def tick(self) -> None:
        """Work out the frame and publish it when it changed."""
        with self._lock:
            frame = self._frame()
            if frame == self._last:
                return
            self._last = frame
        self._bus.publish(frame)

    def start(self) -> None:
        self._thread = threading.Thread(
            target=self._run, name="lyrics-publisher", daemon=True
        )
        self._thread.start()

    def close(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=3.0)

    def _run(self) -> None:
        next_refresh = time.monotonic() + self._refresh_s
        self.refresh()
        self._safe_tick()
        while not self._stop.wait(self._tick_s):
            if time.monotonic() >= next_refresh:
                next_refresh = time.monotonic() + self._refresh_s
                self.refresh()
            self._safe_tick()

    def _safe_tick(self) -> None:
        try:
            self.tick()
        except Exception:
            log.exception("lyrics tick failed")

    def _load(self, key: tuple[str, str]) -> None:
        title, artist = key
        try:
            result = self._lyrics.find(title, artist)
        except Exception as error:
            log.warning("lyrics loading failed: %s", type(error).__name__)
            result = LyricsResult(LyricsStatus.ERROR)
        self._on_result(key, result)

    def _on_result(self, key: tuple[str, str], result: LyricsResult) -> None:
        with self._lock:
            if key != self._key:
                return  # the track has changed while the lyrics were loading
            self._loaded = True
            if result.status is LyricsStatus.FOUND:
                self._timeline = LyricsTimeline(result.lines)
                return
            sample = self._sample
            now = self._clock()
            if (
                sample is not None
                and current_position(sample.timeline, now) <= INTRO_MAX_POSITION_S
            ):
                title, artist = key
                self._intro_text = f"{artist} — {title}" if artist else title
                self._intro_until = now + INTRO_SECONDS

    def _frame(self) -> LyricsFrameChanged:
        sample = self._sample
        if sample is None or not self._loaded:
            return EMPTY_FRAME
        now = self._clock()
        if self._timeline is None:
            if self._intro_until is not None and now < self._intro_until:
                return LyricsFrameChanged(0, self._intro_text, "")
            return EMPTY_FRAME
        if sample.timeline.playing:
            self._paused_since = None
        else:
            if self._paused_since is None:
                self._paused_since = now
            if now - self._paused_since > PAUSE_HOLD_S:
                return EMPTY_FRAME
        frame = self._timeline.frame(current_position(sample.timeline, now))
        return LyricsFrameChanged(frame.index, frame.current, frame.next)
