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
