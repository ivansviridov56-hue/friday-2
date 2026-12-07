"""Gives the window the keyboard and mouse focus. Live-checked, no unit tests.

A private WinDLL is used on purpose: argument types set on the shared
ctypes.windll.user32 would break pywebview's own calls (see win_minimize.py).
"""

from __future__ import annotations

import ctypes
import logging
from typing import Any

log = logging.getLogger(__name__)


class WindowFocus:
    def __init__(self, window: object) -> None:
        self._window: Any = window
        self._user32: Any = None
        self._kernel32: Any = None

    def activate(self) -> bool:
        """Bring the window to the front and make it the active one. True on success.

        Windows refuses this from a process that does not own the foreground, so the
        calling thread is attached to the foreground window's thread for the call.
        """
        try:
            handle = ctypes.c_void_p(self._window.native.Handle.ToInt64())
            user32 = self._load()
            mine = self._kernel32.GetCurrentThreadId()
            theirs = user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), None)
            attached = bool(theirs) and theirs != mine
            if attached:
                user32.AttachThreadInput(mine, theirs, True)
            try:
                return bool(user32.SetForegroundWindow(handle))
            finally:
                if attached:
                    user32.AttachThreadInput(mine, theirs, False)
        except Exception:
            log.exception("could not activate the window")
            return False

    def _load(self) -> Any:
        if self._user32 is None:
            handle = ctypes.c_void_p
            user32 = ctypes.WinDLL("user32")
            user32.GetForegroundWindow.restype = handle
            user32.GetWindowThreadProcessId.argtypes = [handle, ctypes.c_void_p]
            user32.GetWindowThreadProcessId.restype = ctypes.c_uint
            user32.AttachThreadInput.argtypes = [ctypes.c_uint, ctypes.c_uint, ctypes.c_int]
            user32.SetForegroundWindow.argtypes = [handle]
            self._kernel32 = ctypes.WinDLL("kernel32")
            self._kernel32.GetCurrentThreadId.restype = ctypes.c_uint
            self._user32 = user32
        return self._user32
