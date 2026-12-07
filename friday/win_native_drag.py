"""Start the native Windows window move (the same as dragging a title bar).

pywebview moves a frameless window from JavaScript: every mouse move goes to Python and
becomes one SetWindowPos call. On a transparent window with a blurred background this
looks jerky. Here the move is handed to Windows itself (WM_NCLBUTTONDOWN + HTCAPTION),
which gives the smooth system move loop.

The functions use their own user32 handle, never ctypes.windll.user32: its shared argument
types would break pywebview's own SetWindowPos calls (see win_minimize.py).
"""

from __future__ import annotations

import ctypes
import logging
import sys
from typing import Any

log = logging.getLogger(__name__)

WM_NCLBUTTONDOWN = 0x00A1
HTCAPTION = 2

MODE_POST = "post"  # PostMessage: handled on the window thread, safe from any thread
MODE_SEND = "send"  # ReleaseCapture + SendMessage: blocks until the move ends


class _Point(ctypes.Structure):
    _fields_ = [("x", ctypes.c_int32), ("y", ctypes.c_int32)]


def pack_point(x: int, y: int) -> int:
    """Pack screen coordinates into an lParam (16 bit each, negative values allowed)."""
    return ((y & 0xFFFF) << 16) | (x & 0xFFFF)


def _load_user32() -> Any:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.GetCursorPos.argtypes = [ctypes.c_void_p]
    user32.GetCursorPos.restype = ctypes.c_int
    user32.ReleaseCapture.argtypes = []
    user32.ReleaseCapture.restype = ctypes.c_int
    for name in ("PostMessageW", "SendMessageW"):
        func = getattr(user32, name)
        func.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t]
        func.restype = ctypes.c_ssize_t
    return user32


def begin_native_drag(hwnd: int, mode: str = MODE_POST, user32: Any = None) -> bool:
    """Hand the window move to Windows. Call it while the left mouse button is held down.

    Returns False when it could not start (not Windows, no window, no cursor position).
    """
    if not hwnd:
        return False
    if user32 is None:
        if sys.platform != "win32":
            return False
        user32 = _load_user32()
    point = _Point()
    if not user32.GetCursorPos(ctypes.byref(point)):
        return False
    lparam = pack_point(point.x, point.y)
    if mode == MODE_SEND:
        user32.ReleaseCapture()
        user32.SendMessageW(hwnd, WM_NCLBUTTONDOWN, HTCAPTION, lparam)
    else:
        user32.PostMessageW(hwnd, WM_NCLBUTTONDOWN, HTCAPTION, lparam)
    return True
