"""Mouse buttons for the island panel: "was there a new click?" (Windows only).

The island window lets the mouse through, so it never receives a click. The state of the
buttons is asked from Windows instead, once per frame, while a hotkey-opened panel waits.
"""

from __future__ import annotations

import ctypes
import sys

_VK_LBUTTON = 0x01
_VK_RBUTTON = 0x02
_DOWN = 0x8000


def buttons_down() -> bool:
    """Is the left or the right mouse button held down right now? False off Windows.

    GetAsyncKeyState reports the physical buttons, so swapped buttons do not matter
    (both are watched anyway)."""
    if sys.platform != "win32":
        return False
    get_state = ctypes.WinDLL("user32").GetAsyncKeyState
    get_state.argtypes = [ctypes.c_int]
    get_state.restype = ctypes.c_short
    return any(get_state(vk) & _DOWN for vk in (_VK_LBUTTON, _VK_RBUTTON))


def left_down() -> bool:
    """Is the left mouse button held down right now? False off Windows."""
    if sys.platform != "win32":
        return False
    get_state = ctypes.WinDLL("user32").GetAsyncKeyState
    get_state.argtypes = [ctypes.c_int]
    get_state.restype = ctypes.c_short
    return bool(get_state(_VK_LBUTTON) & _DOWN)


class ClickWatcher:
    """Turns "a button is down" samples into "a new click just happened"."""

    def __init__(self) -> None:
        self._was_down = False

    def update(self, down: bool) -> bool:
        """True on the sample where the button goes from up to down (not while held)."""
        clicked = down and not self._was_down
        self._was_down = down
        return clicked
