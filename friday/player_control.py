"""Runs the player buttons of the island: silently, on a thread of its own."""

from __future__ import annotations

import logging
import queue
import threading
from collections.abc import Callable
from typing import Protocol

from friday.music import PAUSED, RESUMED, SKIPPED, SOUGHT, WENT_BACK

log = logging.getLogger(__name__)

MAX_WAITING = 5  # presses; more of them while Music hangs are dropped
_DONE = frozenset({PAUSED, RESUMED, SKIPPED, SOUGHT, WENT_BACK})


class PlayerActions(Protocol):
    def toggle(self) -> str: ...
    def skip_next(self) -> str: ...
    def skip_previous(self) -> str: ...
    def seek(self, seconds: float) -> str: ...


class PlayerControl:
    """`press(name)` returns at once; nothing is spoken or shown, failures are logged."""

    def __init__(self, music: PlayerActions, refresh: Callable[[], None]) -> None:
        self._actions: dict[str, Callable[[], str]] = {
            "previous": music.skip_previous,
            "toggle": music.toggle,
            "next": music.skip_next,
        }
        self._music = music
        self._refresh = refresh
        self._queue: queue.Queue[tuple[str, float | None] | None] = queue.Queue(
            MAX_WAITING
        )
        self._closed = threading.Event()
        self._thread: threading.Thread | None = None

    def press(self, name: str) -> None:
        if name in self._actions:
            self._put(name, None)

    def seek(self, seconds: float) -> None:
        """Jump to `seconds` of the track (a click on the progress bar)."""
        self._put("seek", seconds)

    def _put(self, name: str, seconds: float | None) -> None:
        if self._closed.is_set():
            return
        try:
            self._queue.put_nowait((name, seconds))
        except queue.Full:
            log.warning("player: too many presses are waiting, %s dropped", name)

    def run_one(self, name: str, seconds: float | None = None) -> None:
        try:
            if name == "seek" and seconds is not None:
                result = self._music.seek(seconds)
            else:
                result = self._actions[name]()
            if result not in _DONE:
                log.warning("player: %s failed: %s", name, result)
            self._refresh()
        except Exception:
            log.exception("player: %s failed", name)

    def start(self) -> None:
        self._thread = threading.Thread(
            target=self._run, name="player-control", daemon=True
        )
        self._thread.start()

    def close(self) -> None:
        self._closed.set()
        try:
            self._queue.put_nowait(None)  # wakes the thread
        except queue.Full:
            pass  # it is busy and will see the flag
        if self._thread is not None:
            self._thread.join(timeout=3.0)

    def _run(self) -> None:
        while True:
            item = self._queue.get()
            if item is None or self._closed.is_set():
                return
            self.run_one(*item)
