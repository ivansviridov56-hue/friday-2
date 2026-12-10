"""Execute safe Windows desktop actions: volume, minimize-all, lock, settings.

All actions speak via a reply string. Callers decide whether to say it aloud.
This module never touches voice or the assistant; it only wraps OS calls.

Design notes:
- Volume actions reuse the already-wired Win32VolumeController (Protocol).
- minimize_all and lock_pc use ctypes on win32; on other platforms they log
  and return a failure string so tests can run without Windows.
- open_settings launches "ms-settings:" via os.startfile on Windows.
"""

from __future__ import annotations

import ctypes
import logging
import os
import sys
from collections.abc import Callable
from typing import Protocol

from friday.volume_control import VolumeController, clamp_percent

log = logging.getLogger(__name__)

_VOLUME_STEP = 10  # percent per up/down voice command


# ---------------------------------------------------------------------------
# Protocol so tests can inject a stub
# ---------------------------------------------------------------------------


class WindowsActions(Protocol):
    def volume_up(self, step: int = _VOLUME_STEP) -> str: ...
    def volume_down(self, step: int = _VOLUME_STEP) -> str: ...
    def volume_set(self, percent: int) -> str: ...
    def volume_mute(self) -> str: ...
    def volume_unmute(self) -> str: ...
    def minimize_all(self) -> str: ...
    def lock_pc(self) -> str: ...
    def open_settings(self) -> str: ...


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _win32_only(action: str) -> str:
    log.warning("%s skipped: not on Windows", action)
    return f"Это работает только на Windows ({action})."


def _clamp_step(step: int) -> int:
    return max(1, min(100, int(step)))


# ---------------------------------------------------------------------------
# Real implementation
# ---------------------------------------------------------------------------


class Win32WindowsActions:
    """Runs real Windows OS calls. Only create this on win32."""

    def __init__(
        self,
        volume: VolumeController,
        *,
        on_volume_changed: Callable[[int, bool], None] | None = None,
    ) -> None:
        self._volume = volume
        self._on_volume_changed = on_volume_changed

    def _notify_volume(self, percent: int, muted: bool) -> None:
        if self._on_volume_changed is None:
            return
        try:
            self._on_volume_changed(percent, muted)
        except Exception:
            log.warning("on_volume_changed callback failed", exc_info=True)

    # --- volume ---

    def volume_up(self, step: int = _VOLUME_STEP) -> str:
        reading = self._volume.read()
        if reading is None:
            return "Не удалось прочитать громкость."
        new_pct = clamp_percent(reading.percent + _clamp_step(step))
        ok = self._volume.set_volume(new_pct, muted=False)
        if not ok:
            return "Не получилось изменить громкость."
        self._notify_volume(new_pct, False)
        return f"Громкость: {new_pct}%."

    def volume_down(self, step: int = _VOLUME_STEP) -> str:
        reading = self._volume.read()
        if reading is None:
            return "Не удалось прочитать громкость."
        new_pct = clamp_percent(reading.percent - _clamp_step(step))
        ok = self._volume.set_volume(new_pct, muted=reading.muted)
        if not ok:
            return "Не получилось изменить громкость."
        self._notify_volume(new_pct, reading.muted)
        return f"Громкость: {new_pct}%."

    def volume_set(self, percent: int) -> str:
        target = clamp_percent(percent)
        ok = self._volume.set_volume(target, muted=False)
        if not ok:
            return "Не получилось установить громкость."
        self._notify_volume(target, False)
        return f"Громкость: {target}%."

    def volume_mute(self) -> str:
        reading = self._volume.read()
        if reading is None:
            return "Не удалось прочитать состояние звука."
        ok = self._volume.set_volume(reading.percent, muted=True)
        if not ok:
            return "Не получилось выключить звук."
        self._notify_volume(reading.percent, True)
        return "Звук выключен."

    def volume_unmute(self) -> str:
        reading = self._volume.read()
        if reading is None:
            return "Не удалось прочитать состояние звука."
        ok = self._volume.set_volume(reading.percent, muted=False)
        if not ok:
            return "Не получилось включить звук."
        self._notify_volume(reading.percent, False)
        return "Звук включён."

    # --- desktop ---

    def minimize_all(self) -> str:
        if sys.platform != "win32":
            return _win32_only("minimize_all")
        try:
            # VK_LWIN (0x5B) + D minimises all windows
            user32 = ctypes.windll.user32
            user32.keybd_event(0x5B, 0, 0, 0)         # WIN down
            user32.keybd_event(0x44, 0, 0, 0)         # D down
            user32.keybd_event(0x44, 0, 0x0002, 0)    # D up
            user32.keybd_event(0x5B, 0, 0x0002, 0)    # WIN up
            return "Свернула."
        except Exception:
            log.exception("minimize_all failed")
            return "Не получилось свернуть окна."

    def lock_pc(self) -> str:
        if sys.platform != "win32":
            return _win32_only("lock_pc")
        try:
            ok = ctypes.windll.user32.LockWorkStation()
            if not ok:
                log.warning("LockWorkStation returned false")
                return "Не получилось заблокировать компьютер."
            return "Блокирую."
        except Exception:
            log.exception("lock_pc failed")
            return "Не получилось заблокировать компьютер."

    def open_settings(self) -> str:
        if sys.platform != "win32":
            return _win32_only("open_settings")
        try:
            os.startfile("ms-settings:")  # type: ignore[attr-defined]  # Windows only
            return "Открываю настройки."
        except Exception:
            log.exception("open_settings failed")
            return "Не получилось открыть настройки."
