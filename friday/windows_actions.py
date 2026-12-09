"""Execute safe Windows desktop actions: volume, minimize-all, lock, settings.

All actions speak via a reply string. Callers decide whether to say it aloud.
This module never touches voice or the assistant; it only wraps OS calls.

Design notes:
- Volume actions reuse the already-wired Win32VolumeController (Protocol).
- minimize_all and lock_pc use ctypes on win32; on other platforms they log
  and return a failure string so tests can run without Windows.
- open_settings spawns "ms-settings:" which opens the Settings app.
"""

from __future__ import annotations

import ctypes
import logging
import subprocess
import sys
from typing import Protocol

from friday.volume_control import VolumeController, VolumeReading, clamp_percent

log = logging.getLogger(__name__)

_VOLUME_STEP = 10  # percent per up/down voice command

# ---------------------------------------------------------------------------
# Protocol so tests can inject a stub
# ---------------------------------------------------------------------------

class WindowsActions(Protocol):
    def volume_up(self) -> str: ...
    def volume_down(self) -> str: ...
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


def _send_key_vk(vk: int) -> None:
    """Send a single keydown+keyup via SendInput."""
    INPUT_KEYBOARD = 1
    KEYEVENTF_KEYUP = 0x0002

    class _KEYBDINPUT(ctypes.Structure):
        _fields_ = [
            ("wVk", ctypes.c_ushort),
            ("wScan", ctypes.c_ushort),
            ("dwFlags", ctypes.c_ulong),
            ("time", ctypes.c_ulong),
            ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
        ]

    class _INPUT(ctypes.Structure):
        _fields_ = [("type", ctypes.c_ulong), ("ki", _KEYBDINPUT), ("padding", ctypes.c_ubyte * 8)]

    down = _INPUT(type=INPUT_KEYBOARD, ki=_KEYBDINPUT(wVk=vk))
    up = _INPUT(type=INPUT_KEYBOARD, ki=_KEYBDINPUT(wVk=vk, dwFlags=KEYEVENTF_KEYUP))
    ctypes.windll.user32.SendInput(1, ctypes.byref(down), ctypes.sizeof(_INPUT))
    ctypes.windll.user32.SendInput(1, ctypes.byref(up), ctypes.sizeof(_INPUT))


# ---------------------------------------------------------------------------
# Real implementation
# ---------------------------------------------------------------------------

class Win32WindowsActions:
    """Runs real Windows OS calls. Only create this on win32."""

    def __init__(self, volume: VolumeController) -> None:
        self._volume = volume

    # --- volume ---

    def volume_up(self) -> str:
        reading = self._volume.read()
        if reading is None:
            return "Не удалось прочитать громкость."
        new_pct = clamp_percent(reading.percent + _VOLUME_STEP)
        ok = self._volume.set_volume(new_pct, muted=False)
        if not ok:
            return "Не получилось изменить громкость."
        return f"Громкость: {new_pct}%."

    def volume_down(self) -> str:
        reading = self._volume.read()
        if reading is None:
            return "Не удалось прочитать громкость."
        new_pct = clamp_percent(reading.percent - _VOLUME_STEP)
        ok = self._volume.set_volume(new_pct, muted=reading.muted)
        if not ok:
            return "Не получилось изменить громкость."
        return f"Громкость: {new_pct}%."

    def volume_set(self, percent: int) -> str:
        ok = self._volume.set_volume(percent, muted=False)
        if not ok:
            return "Не получилось установить громкость."
        return f"Громкость: {percent}%."

    def volume_mute(self) -> str:
        reading = self._volume.read()
        if reading is None:
            return "Не удалось прочитать состояние звука."
        ok = self._volume.set_volume(reading.percent, muted=True)
        if not ok:
            return "Не получилось выключить звук."
        return "Звук выключен."

    def volume_unmute(self) -> str:
        reading = self._volume.read()
        if reading is None:
            return "Не удалось прочитать состояние звука."
        ok = self._volume.set_volume(reading.percent, muted=False)
        if not ok:
            return "Не получилось включить звук."
        return "Звук включён."

    # --- desktop ---

    def minimize_all(self) -> str:
        if sys.platform != "win32":
            return _win32_only("minimize_all")
        try:
            # VK_LWIN (0x5B) + D minimises all windows
            ctypes.windll.user32.keybd_event(0x5B, 0, 0, 0)         # WIN down
            ctypes.windll.user32.keybd_event(0x44, 0, 0, 0)         # D down
            ctypes.windll.user32.keybd_event(0x44, 0, 0x0002, 0)    # D up
            ctypes.windll.user32.keybd_event(0x5B, 0, 0x0002, 0)    # WIN up
            return "Свернула."
        except Exception:
            log.exception("minimize_all failed")
            return "Не получилось свернуть окна."

    def lock_pc(self) -> str:
        if sys.platform != "win32":
            return _win32_only("lock_pc")
        try:
            ctypes.windll.user32.LockWorkStation()
            return "Блокирую."
        except Exception:
            log.exception("lock_pc failed")
            return "Не получилось заблокировать компьютер."

    def open_settings(self) -> str:
        if sys.platform != "win32":
            return _win32_only("open_settings")
        try:
            subprocess.Popen(["start", "ms-settings:"], shell=True)
            return "Открываю настройки."
        except Exception:
            log.exception("open_settings failed")
            return "Не получилось открыть настройки."