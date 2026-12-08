"""Watches Windows master volume and handles suppressed volume-key steps."""

from __future__ import annotations

import logging
import queue
import threading

from friday.ui_events import (
    IslandVolumeChanged,
    SystemAudioSilentChanged,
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
        watch_silence: bool = False,
    ) -> None:
        self._bus = bus
        self._controller = controller
        self._interval = interval
        self._enabled = bool(enabled)
        self._watch_silence = bool(watch_silence)
        self._last: VolumeReading | None = None
        self._last_silent = False
        self._initialized = False
        self._resync = False  # after the indicator is switched on: the first reading is only a baseline
        self._healthy = True  # False while Core Audio cannot be read or written
        self._warned = False
        self._failing = False
        self._lock = threading.Lock()
        self._actions: queue.SimpleQueue[str] = queue.SimpleQueue()
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    @property
    def healthy(self) -> bool:
        """False while the volume cannot be read or set: the key hook then leaves the keys to Windows."""
        return self._healthy

    def _is_polling(self) -> bool:
        with self._lock:
            return self._enabled or self._watch_silence

    def set_enabled(self, enabled: bool) -> None:
        with self._lock:
            if enabled and not self._enabled:
                self._resync = True  # polling was off: do not show what changed meanwhile
            self._enabled = bool(enabled)
        self._wake.set()

    def set_watch_silence(self, watch: bool) -> None:
        emit_clear = False
        with self._lock:
            watch_bool = bool(watch)
            if watch_bool and not self._watch_silence and not self._enabled:
                self._resync = True
            if not watch_bool and self._last_silent:
                self._last_silent = False
                emit_clear = True
            self._watch_silence = watch_bool
        if emit_clear:
            self._bus.publish(SystemAudioSilentChanged(False))
        self._wake.set()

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
            if self._is_polling():  # no Core Audio polling while indicator & silence watch are off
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
            self._mark_unhealthy("volume keys: cannot read the volume, the key press is lost")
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
                self._healthy = True
                self._record(updated, emit=True)
            else:
                self._mark_unhealthy("volume keys: cannot set the volume, the key press is lost")
        elif not self._initialized:
            self._last = current
            self._initialized = True

    def _update_silence(self, silent: bool) -> None:
        with self._lock:
            if not self._watch_silence or silent == self._last_silent:
                return
            self._last_silent = silent
        self._bus.publish(SystemAudioSilentChanged(silent))

    def _poll_reading(self) -> None:
        reading = self._controller.read()
        if reading is None:
            self._healthy = False
            self._update_silence(False)
            return
        self._healthy = True
        self._update_silence(reading.muted or reading.percent == 0)
        if not self._initialized or self._resync:
            self._last = reading
            self._initialized = True
            self._resync = False
            return
        if reading != self._last:
            self._record(reading, emit=True)

    def _mark_unhealthy(self, message: str) -> None:
        self._healthy = False
        if not self._warned:  # once, so a broken audio device does not flood the log
            self._warned = True
            log.warning(message)

    def _record(self, reading: VolumeReading, *, emit: bool) -> None:
        self._update_silence(reading.muted or reading.percent == 0)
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
                # While the indicator is off, sleep until a key press, a switch-on or close wakes the thread.
                self._wake.wait(self._interval if self._is_polling() else None)
                self._wake.clear()
                if self._stop.is_set():
                    break
                self.poll_once()
        finally:
            close_fn = getattr(self._controller, "close", None)
            if callable(close_fn):
                close_fn()
