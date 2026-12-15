"""Tests for single-instance lock and repeat-launch window wake-up."""
from __future__ import annotations

import threading

from friday.single_instance import (
    NullInstanceBackend,
    SingleInstanceGuard,
    WAIT_OBJECT_0,
    WAIT_TIMEOUT,
)


class _FakeBackend:
    def __init__(self) -> None:
        self._next_handle = 10
        self.mutexes: dict[str, int] = {}
        self.events: dict[str, int] = {}
        self.signals: dict[int, threading.Event] = {}
        self.closed: list[int] = []
        self.fail_mutex = False

    def create_mutex(self, name: str) -> tuple[int, bool]:
        if self.fail_mutex:
            return 0, False
        self._next_handle += 1
        handle = self._next_handle
        already = name in self.mutexes
        if not already:
            self.mutexes[name] = handle
        return handle, already

    def create_event(self, name: str) -> int:
        self._next_handle += 1
        handle = self._next_handle
        self.events[name] = handle
        self.signals[handle] = threading.Event()
        return handle

    def open_event(self, name: str) -> int:
        return self.events.get(name, 0)

    def set_event(self, handle: int) -> bool:
        ev = self.signals.get(handle)
        if ev is None:
            return False
        ev.set()
        return True

    def wait_event(self, handle: int, timeout_ms: int) -> int:
        ev = self.signals.get(handle)
        if ev is None:
            return WAIT_TIMEOUT
        if ev.wait(timeout_ms / 1000.0):
            ev.clear()
            return WAIT_OBJECT_0
        return WAIT_TIMEOUT

    def close_handle(self, handle: int) -> None:
        self.closed.append(handle)


def test_first_acquire_wins_and_second_closes_duplicate() -> None:
    backend = _FakeBackend()
    first = SingleInstanceGuard(backend, poll_ms=10)
    second = SingleInstanceGuard(backend, poll_ms=10)

    assert first.acquire() is True
    assert first.acquire() is True  # idempotent on same guard
    assert second.acquire() is False
    assert len(backend.closed) == 1

    first.close()
    assert len(backend.closed) == 3  # duplicate mutex + event + primary mutex


def test_acquire_fails_open_when_mutex_unavailable() -> None:
    backend = _FakeBackend()
    backend.fail_mutex = True
    guard = SingleInstanceGuard(backend)

    assert guard.acquire() is True
    assert guard.start_listener(lambda: None) is False
    guard.close()


def test_notify_existing_returns_false_without_event() -> None:
    backend = _FakeBackend()
    guard = SingleInstanceGuard(backend)

    assert guard.notify_existing() is False


def test_listener_fires_on_notify_and_survives_callback_error() -> None:
    backend = _FakeBackend()
    primary = SingleInstanceGuard(backend, poll_ms=20)
    secondary = SingleInstanceGuard(backend, poll_ms=20)
    assert primary.acquire() is True

    calls = 0
    woken = threading.Event()

    def on_show() -> None:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise RuntimeError("transient ui error")
        woken.set()

    assert primary.start_listener(on_show) is True
    assert primary.start_listener(on_show) is False  # already running

    try:
        assert secondary.notify_existing() is True
        # Wait briefly for first callback to run, then notify again.
        deadline = threading.Event()
        deadline.wait(0.05)
        assert secondary.notify_existing() is True
        assert woken.wait(1.0) is True
        assert calls >= 2
    finally:
        primary.close()


def test_null_instance_backend_is_safe() -> None:
    backend = NullInstanceBackend()
    assert backend.create_mutex("m") == (1, False)
    assert backend.create_event("e") == 0
    assert backend.open_event("e") == 0
    assert backend.set_event(1) is False
    assert backend.wait_event(1, 10) == WAIT_TIMEOUT
    backend.close_handle(1)


def test_mutex_and_event_names_keep_local_prefix() -> None:
    from friday.single_instance import MUTEX_NAME, SHOW_EVENT_NAME

    assert MUTEX_NAME == r"Local\Friday2Instance"
    assert SHOW_EVENT_NAME == r"Local\Friday2ShowWindow"
