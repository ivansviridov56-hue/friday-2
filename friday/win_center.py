"""Centers the desktop window on its monitor work area at startup.

A private WinDLL is used on purpose: argument types set on the shared
ctypes.windll.user32 would break pywebview's own calls (see win_minimize.py).
"""

from __future__ import annotations

import ctypes
import logging
from ctypes import wintypes
from typing import Any

log = logging.getLogger(__name__)

MONITOR_DEFAULTTONEAREST = 2
SWP_MOVE_ONLY = 0x0001 | 0x0004 | 0x0010  # keep size, z-order and focus


class _MonitorInfo(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", wintypes.RECT),
        ("rcWork", wintypes.RECT),
        ("dwFlags", wintypes.DWORD),
    ]


def centered_origin(
    window_size: tuple[int, int],
    work_area: tuple[int, int, int, int],
) -> tuple[int, int]:
    """Top-left (x, y) centering `window_size` inside `work_area` (l, t, r, b).

    If the window is taller than the work area, its top stays at `work_area[1]`
    so the title bar and window controls stay reachable.
    """
    win_w, win_h = window_size
    left, top, right, bottom = work_area
    work_w = max(0, right - left)
    work_h = max(0, bottom - top)
    x = left + (work_w - win_w) // 2
    y = top + max(0, (work_h - win_h) // 2)
    return x, y


def center_window(window: object) -> bool:
    """Move `window` to the center of its monitor work area. True on success."""
    try:
        native: Any = getattr(window, "native", None)
        if native is None:
            return False
        hwnd = ctypes.c_void_p(native.Handle.ToInt64())
        user32 = _load_user32()
        rect = wintypes.RECT()
        if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            return False
        monitor = user32.MonitorFromWindow(hwnd, MONITOR_DEFAULTTONEAREST)
        if not monitor:
            return False
        info = _MonitorInfo(cbSize=ctypes.sizeof(_MonitorInfo))
        if not user32.GetMonitorInfoW(monitor, ctypes.byref(info)):
            return False
        x, y = centered_origin(
            (rect.right - rect.left, rect.bottom - rect.top),
            (info.rcWork.left, info.rcWork.top, info.rcWork.right, info.rcWork.bottom),
        )
        return bool(user32.SetWindowPos(hwnd, None, x, y, 0, 0, SWP_MOVE_ONLY))
    except Exception:
        log.exception("could not center the window")
        return False


def _load_user32() -> Any:
    handle = ctypes.c_void_p
    user32 = ctypes.WinDLL("user32")
    user32.GetWindowRect.argtypes = [handle, ctypes.POINTER(wintypes.RECT)]
    user32.MonitorFromWindow.restype = handle
    user32.MonitorFromWindow.argtypes = [handle, wintypes.DWORD]
    user32.GetMonitorInfoW.argtypes = [handle, ctypes.POINTER(_MonitorInfo)]
    user32.SetWindowPos.argtypes = (
        [handle, handle] + [ctypes.c_int] * 4 + [ctypes.c_uint]
    )
    return user32
