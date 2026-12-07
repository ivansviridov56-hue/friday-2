"""Lets the island window catch the mouse only where the open panel is (Windows only).

The island window is click-through (`WS_EX_TRANSPARENT`), so every click reaches the
program below it. While the panel is open and the cursor is over it, the window turns
solid; anywhere else it stays click-through. The window never takes the focus.
"""

from __future__ import annotations

import ctypes
import sys
from collections.abc import Callable

_GWL_EXSTYLE = -20
_WS_EX_TRANSPARENT = 0x00000020
_IDC_ARROW = 32512


def set_click_through(hwnd: int, through: bool) -> None:
    """Make the window pass the mouse through (True) or catch it (False). No-op off Windows."""
    if sys.platform != "win32" or not hwnd:
        return
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    get_long = user32.GetWindowLongPtrW
    set_long = user32.SetWindowLongPtrW
    get_long.argtypes = [ctypes.c_void_p, ctypes.c_int]
    get_long.restype = ctypes.c_ssize_t
    set_long.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_ssize_t]
    set_long.restype = ctypes.c_ssize_t
    style = get_long(hwnd, _GWL_EXSTYLE)
    wanted = style | _WS_EX_TRANSPARENT if through else style & ~_WS_EX_TRANSPARENT
    if wanted != style:
        set_long(hwnd, _GWL_EXSTYLE, wanted)


def refresh_cursor() -> None:
    """Show the arrow now. No-op off Windows. Call it from the thread of the island window.

    Windows asks a window for its cursor only when the mouse moves. When the panel opens
    under a still mouse, the cursor of the program below would stay (it could be a busy
    ring), so the arrow is set at once.
    """
    if sys.platform != "win32":
        return
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.LoadCursorW.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    user32.LoadCursorW.restype = ctypes.c_void_p
    user32.SetCursor.argtypes = [ctypes.c_void_p]
    user32.SetCursor.restype = ctypes.c_void_p
    arrow = user32.LoadCursorW(None, ctypes.c_void_p(_IDC_ARROW))
    if arrow:
        user32.SetCursor(arrow)


def apply_input_mode(
    hwnd: int,
    through: bool,
    set_through: Callable[[int, bool], None] = set_click_through,
    refresh: Callable[[], None] = refresh_cursor,
) -> None:
    """Switch the window between click-through and solid; a solid window shows the arrow."""
    set_through(hwnd, through)
    if not through:
        refresh()


class InputGate:
    """Remembers whether the window is solid and calls `apply(click_through)` on changes.

    It starts click-through, like the window itself.
    """

    def __init__(self, apply: Callable[[bool], None]) -> None:
        self._apply = apply
        self._solid = False

    @property
    def solid(self) -> bool:
        return self._solid

    def update(self, solid: bool) -> bool:
        """Returns True when the state changed."""
        if solid == self._solid:
            return False
        self._solid = solid
        self._apply(not solid)
        return True
