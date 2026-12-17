"""Mouse buttons for the island panel: "was there a new click?" (Windows only).

The island window lets the mouse through, so it never receives a click. The state of the
buttons is asked from Windows instead, once per frame, while a hotkey-opened panel waits.
"""

from __future__ import annotations

import ctypes
import sys
from collections.abc import Callable
from functools import cache

_VK_LBUTTON = 0x01
_VK_RBUTTON = 0x02
_DOWN = 0x8000


@cache
def _key_state() -> Callable[[int], int]:
    """Bind the Windows API once. Button values are always read live."""
    get_state = ctypes.WinDLL("user32").GetAsyncKeyState
    get_state.argtypes = [ctypes.c_int]
    get_state.restype = ctypes.c_short
    return get_state


def left_down() -> bool:
    """Is the physical left mouse button held down?"""
    return sys.platform == "win32" and bool(_key_state()(_VK_LBUTTON) & _DOWN)


def right_down() -> bool:
    """Is the physical right mouse button held down?"""
    return sys.platform == "win32" and bool(_key_state()(_VK_RBUTTON) & _DOWN)


def buttons_down() -> bool:
    """Is either mouse button held down? False off Windows."""
    return left_down() or right_down()


class ClickWatcher:
    """Turns "a button is down" samples into "a new click just happened"."""

    def __init__(self) -> None:
        self._was_down = False

    def update(self, down: bool) -> bool:
        """True on the sample where the button goes from up to down (not while held)."""
        clicked = down and not self._was_down
        self._was_down = down
        return clicked
