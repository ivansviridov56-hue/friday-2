"""The native window move: the message it sends and when it refuses."""

from __future__ import annotations

import ctypes

from friday import window_drag_probe
from friday.win_native_drag import (
    HTCAPTION,
    MODE_POST,
    MODE_SEND,
    WM_NCLBUTTONDOWN,
    begin_native_drag,
    pack_point,
)


class FakeUser32:
    def __init__(self, x: int = 300, y: int = 200, ok: bool = True) -> None:
        self.calls: list[tuple] = []
        self._pos = (x, y)
        self._ok = ok

    def GetCursorPos(self, ref) -> int:
        if self._ok:
            ref._obj.x, ref._obj.y = self._pos
        return 1 if self._ok else 0

    def ReleaseCapture(self) -> int:
        self.calls.append(("release",))
        return 1

    def PostMessageW(self, hwnd, msg, wparam, lparam) -> int:
        self.calls.append(("post", hwnd, msg, wparam, lparam))
        return 1

    def SendMessageW(self, hwnd, msg, wparam, lparam) -> int:
        self.calls.append(("send", hwnd, msg, wparam, lparam))
        return 0


def test_pack_point_puts_x_low_and_y_high() -> None:
    assert pack_point(300, 200) == (200 << 16) | 300


def test_pack_point_keeps_negative_coordinates_of_a_left_monitor() -> None:
    value = pack_point(-5, -7)
    assert value & 0xFFFF == 0xFFFB and value >> 16 == 0xFFF9


def test_post_mode_sends_the_title_bar_press_with_the_cursor_position() -> None:
    fake = FakeUser32()
    assert begin_native_drag(42, MODE_POST, user32=fake)
    assert fake.calls == [("post", 42, WM_NCLBUTTONDOWN, HTCAPTION, pack_point(300, 200))]


def test_send_mode_releases_the_capture_first() -> None:
    fake = FakeUser32()
    assert begin_native_drag(42, MODE_SEND, user32=fake)
    assert [call[0] for call in fake.calls] == ["release", "send"]


def test_it_refuses_without_a_window_or_a_cursor_position() -> None:
    fake = FakeUser32()
    assert not begin_native_drag(0, user32=fake)
    assert not begin_native_drag(42, user32=FakeUser32(ok=False))
    assert fake.calls == []


def test_it_does_nothing_off_windows() -> None:
    import sys

    if sys.platform != "win32":
        assert not begin_native_drag(42)


def test_the_point_structure_matches_the_windows_one() -> None:
    from friday.win_native_drag import _Point

    assert ctypes.sizeof(_Point) == 8


def test_probe_has_exactly_one_strip_moved_by_pywebview() -> None:
    assert window_drag_probe.HTML.count("pywebview-drag-region") == 1
    assert "drag_send" in window_drag_probe.HTML and "drag_post" in window_drag_probe.HTML
