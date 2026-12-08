"""Watches Windows master volume and handles suppressed volume-key steps."""

from __future__ import annotations

import logging
import queue
import threading

from friday.ui_events import (
    IslandVolumeChanged,
    UiEvent,
    UiEventBus,
    VolumeIndicatorTriggered,
)
from friday.volume_control import VolumeController, VolumeReading, step_volume

log = logging.getLogger(__name__)

POLL_SECONDS = 0.08


class VolumePublisher:
    """Single-thread Core Audio poller + action runner for the volume indicator."""

    def __init__(
        self,
        bus: UiEventBus,
        controller: VolumeController,
        interval: float = POLL_SECONDS,
        *,
        enabled: bool = True,
    ) -> None:
        self._bus = bus
        self._controller = controller
        self._interval = interval
        self._enabled = bool(enabled)
        self._last: VolumeReading | None = None
        self._initialized = False
        self._failing = False
        self._lock = threading.Lock()
        self._actions: queue.SimpleQueue[str] = queue.SimpleQueue()
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def set_enabled(self, enabled: bool) -> None:
        with self._lock:
            self._enabled = bool(enabled)

    def on_event(self, event: UiEvent) -> None:
        if isinstance(event, IslandVolumeChanged):
            self.set_enabled(event.enabled)

    def enqueue(self, action: str) -> None:
        if action in ("up", "down", "mute"):
            self._actions.put(action)
            self._wake.set()

    def poll_once(self) -> None:
        try:
            self._drain_actions()
            self._poll_reading()
            self._failing = False
        except Exception:
            if not self._failing:
                log.exception("volume polling failed")
            self._failing = True

    def _drain_actions(self) -> None:
        pending: list[str] = []
        while True:
            try:
                pending.append(self._actions.get_nowait())
            except queue.Empty:
                break
        if not pending:
            return
        current = self._controller.read() or self._last
        if current is None:
            return
        updated = current
        changed = False
        for action in pending:
            nxt = step_volume(updated, action)
            if nxt is not None and nxt != updated:
                updated = nxt
                changed = True
        if changed:
            if self._controller.set_volume(updated.percent, updated.muted):
                self._record(updated, emit=True)
        elif not self._initialized:
            self._last = current
            self._initialized = True

    def _poll_reading(self) -> None:
        reading = self._controller.read()
        if reading is None:
            return
        if not self._initialized:
            self._last = reading
            self._initialized = True
            return
        if reading != self._last:
            self._record(reading, emit=True)

    def _record(self, reading: VolumeReading, *, emit: bool) -> None:
        with self._lock:
            self._last = reading
            self._initialized = True
            should_emit = emit and self._enabled
        if should_emit:
            self._bus.publish(VolumeIndicatorTriggered(reading.percent, reading.muted))

    def start(self) -> None:
        if self._thread is not None:
            return
        self._thread = threading.Thread(
            target=self._run, name="volume-publisher", daemon=True
        )
        self._thread.start()

    def close(self) -> None:
        self._stop.set()
        self._wake.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None

    def _run(self) -> None:
        try:
            self.poll_once()
            while not self._stop.is_set():
                self._wake.wait(self._interval)
                self._wake.clear()
                if self._stop.is_set():
                    break
                self.poll_once()
        finally:
            close_fn = getattr(self._controller, "close", None)
            if callable(close_fn):
                close_fn()
