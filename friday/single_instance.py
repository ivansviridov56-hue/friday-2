"""Single-instance mutex and show-window signal for desktop launches."""
from __future__ import annotations

import logging
import sys
import threading
from collections.abc import Callable
from typing import Protocol

log = logging.getLogger(__name__)

MUTEX_NAME = r"Local\Friday2Instance"
SHOW_EVENT_NAME = r"Local\Friday2ShowWindow"
ERROR_ALREADY_EXISTS = 183
EVENT_MODIFY_STATE = 0x0002
WAIT_OBJECT_0 = 0
WAIT_TIMEOUT = 0x0102
DEFAULT_POLL_MS = 300


class InstanceBackend(Protocol):
    def create_mutex(self, name: str) -> tuple[int, bool]:
        """Return (handle, already_exists). handle == 0 means failure."""
        ...

    def create_event(self, name: str) -> int:
        """Create an auto-reset event; return handle or 0."""
        ...

    def open_event(self, name: str) -> int:
        """Open an existing event for signaling; return handle or 0."""
        ...

    def set_event(self, handle: int) -> bool:
        ...

    def wait_event(self, handle: int, timeout_ms: int) -> int:
        ...

    def close_handle(self, handle: int) -> None:
        ...


class NullInstanceBackend:
    """Fallback backend when running outside Windows."""

    def create_mutex(self, name: str) -> tuple[int, bool]:
        return 1, False

    def create_event(self, name: str) -> int:
        return 0

    def open_event(self, name: str) -> int:
        return 0

    def set_event(self, handle: int) -> bool:
        return False

    def wait_event(self, handle: int, timeout_ms: int) -> int:
        return WAIT_TIMEOUT

    def close_handle(self, handle: int) -> None:
        pass


class Win32InstanceBackend:
    """Win32 kernel32 mutex + auto-reset event backend via ctypes."""

    def __init__(self) -> None:
        import ctypes
        from ctypes import wintypes

        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateMutexW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR]
        k32.CreateMutexW.restype = wintypes.HANDLE
        k32.CreateEventW.argtypes = [
            wintypes.LPVOID,
            wintypes.BOOL,
            wintypes.BOOL,
            wintypes.LPCWSTR,
        ]
        k32.CreateEventW.restype = wintypes.HANDLE
        k32.OpenEventW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
        k32.OpenEventW.restype = wintypes.HANDLE
        k32.SetEvent.argtypes = [wintypes.HANDLE]
        k32.SetEvent.restype = wintypes.BOOL
        k32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        k32.WaitForSingleObject.restype = wintypes.DWORD
        k32.CloseHandle.argtypes = [wintypes.HANDLE]
        k32.CloseHandle.restype = wintypes.BOOL
        self._ctypes = ctypes
        self._k32 = k32

    def create_mutex(self, name: str) -> tuple[int, bool]:
        self._ctypes.set_last_error(0)
        handle = int(self._k32.CreateMutexW(None, False, name) or 0)
        already = self._ctypes.get_last_error() == ERROR_ALREADY_EXISTS
        return handle, already

    def create_event(self, name: str) -> int:
        return int(self._k32.CreateEventW(None, False, False, name) or 0)

    def open_event(self, name: str) -> int:
        return int(self._k32.OpenEventW(EVENT_MODIFY_STATE, False, name) or 0)

    def set_event(self, handle: int) -> bool:
        return bool(self._k32.SetEvent(handle))

    def wait_event(self, handle: int, timeout_ms: int) -> int:
        return int(self._k32.WaitForSingleObject(handle, timeout_ms))

    def close_handle(self, handle: int) -> None:
        if handle:
            self._k32.CloseHandle(handle)


def _default_backend() -> InstanceBackend:
    if sys.platform == "win32":
        return Win32InstanceBackend()
    return NullInstanceBackend()


class SingleInstanceGuard:
    """Ensures only one Friday process runs and wakes it on repeat launches."""

    def __init__(
        self,
        backend: InstanceBackend | None = None,
        *,
        mutex_name: str = MUTEX_NAME,
        event_name: str = SHOW_EVENT_NAME,
        poll_ms: int = DEFAULT_POLL_MS,
    ) -> None:
        self._backend = backend if backend is not None else _default_backend()
        self._mutex_name = mutex_name
        self._event_name = event_name
        self._poll_ms = poll_ms
        self._mutex = 0
        self._event = 0
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def acquire(self) -> bool:
        """Acquire the primary-instance lock. False means another instance is active."""
        if self._mutex:
            return True
        handle, already = self._backend.create_mutex(self._mutex_name)
        if not handle:
            log.warning("single-instance mutex unavailable, continuing")
            return True
        if already:
            self._backend.close_handle(handle)
            return False
        self._mutex = handle
        self._event = self._backend.create_event(self._event_name)
        return True

    def notify_existing(self) -> bool:
        """Ask the already-running instance to show its window."""
        handle = self._backend.open_event(self._event_name)
        if not handle:
            return False
        try:
            return self._backend.set_event(handle)
        finally:
            self._backend.close_handle(handle)

    def start_listener(self, on_show: Callable[[], object]) -> bool:
        """Listen for repeat-launch signals and call `on_show` on each."""
        if not self._event or self._thread is not None:
            return False
        self._stop.clear()

        def _loop() -> None:
            while not self._stop.is_set():
                res = self._backend.wait_event(self._event, self._poll_ms)
                if self._stop.is_set():
                    break
                if res == WAIT_OBJECT_0:
                    try:
                        on_show()
                    except Exception:
                        log.exception("single-instance on_show callback failed")

        self._thread = threading.Thread(
            target=_loop, name="single-instance-listener", daemon=True
        )
        self._thread.start()
        return True

    def close(self) -> None:
        self._stop.set()
        if self._event:
            self._backend.set_event(self._event)
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None
        if self._event:
            self._backend.close_handle(self._event)
            self._event = 0
        if self._mutex:
            self._backend.close_handle(self._mutex)
            self._mutex = 0
