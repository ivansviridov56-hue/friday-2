"""The global hotkey of the island panel (Windows only).

One thread owns RegisterHotKey and its message loop, because a hotkey belongs to the
thread that registered it. Changing the hotkey stops that thread and starts a new one.
"""

from __future__ import annotations

import ctypes
import logging
import sys
import threading
from collections.abc import Callable
from ctypes import wintypes

from friday.hotkey_spec import hotkey_to_win, normalize_hotkey

log = logging.getLogger(__name__)

_WM_HOTKEY = 0x0312
_WM_QUIT = 0x0012
_MOD_NOREPEAT = 0x4000  # holding the keys down does not repeat the press
_HOTKEY_ID = 1
_STOP_TIMEOUT_S = 1.0


class HotkeyListener:
    """`on_press()` runs on the hotkey thread; `on_result(hotkey, ok, error_code)` too."""

    def __init__(
        self,
        on_press: Callable[[], None],
        on_result: Callable[[str, bool, int], None],
    ) -> None:
        self._on_press = on_press
        self._on_result = on_result
        self._current = ""
        self._thread: threading.Thread | None = None
        self._thread_id = 0

    def set_hotkey(self, hotkey: str) -> None:
        """"" = no hotkey. Does nothing if it is the one already registered."""
        wanted = normalize_hotkey(hotkey) or ""
        if wanted == self._current:
            return
        self._stop()
        self._current = wanted
        if wanted and sys.platform == "win32":
            self._start(wanted)

    def close(self) -> None:
        self._stop()
        self._current = ""

    def _start(self, hotkey: str) -> None:
        spec = hotkey_to_win(hotkey)
        if spec is None:
            return
        registered = threading.Event()
        self._thread = threading.Thread(
            target=self._run,
            args=(spec, hotkey, registered),
            name="island-hotkey",
            daemon=True,
        )
        self._thread.start()
        registered.wait(_STOP_TIMEOUT_S)

    def _stop(self) -> None:
        thread, self._thread = self._thread, None
        if thread is None:
            return
        if thread.is_alive() and self._thread_id:
            ctypes.WinDLL("user32").PostThreadMessageW(self._thread_id, _WM_QUIT, 0, 0)
        thread.join(_STOP_TIMEOUT_S)
        self._thread_id = 0

    def _run(
        self, spec: tuple[int, int], hotkey: str, registered: threading.Event
    ) -> None:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32")
        self._thread_id = kernel32.GetCurrentThreadId()
        message = wintypes.MSG()
        user32.PeekMessageW(ctypes.byref(message), None, 0, 0, 0)  # creates the queue
        modifiers, key = spec
        ok = bool(user32.RegisterHotKey(None, _HOTKEY_ID, modifiers | _MOD_NOREPEAT, key))
        code = 0 if ok else ctypes.get_last_error()
        registered.set()
        try:
            self._on_result(hotkey, ok, code)
        except Exception:  # noqa: BLE001 - a broken callback must not kill the loop
            log.exception("island hotkey: the result callback failed")
        if not ok:
            return
        try:
            while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
                if message.message == _WM_HOTKEY:
                    try:
                        self._on_press()
                    except Exception:  # noqa: BLE001
                        log.exception("island hotkey: the press callback failed")
        finally:
            user32.UnregisterHotKey(None, _HOTKEY_ID)
