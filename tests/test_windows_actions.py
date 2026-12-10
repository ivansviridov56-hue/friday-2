"""Tests for Win32WindowsActions using a stub VolumeController.

No real Windows API is called: the stub returns controlled VolumeReadings.
"""

from __future__ import annotations

from friday.volume_control import VolumeReading
from friday.windows_actions import Win32WindowsActions, _VOLUME_STEP


class _StubVolume:
    """Fake VolumeController with recorded set_volume calls."""

    def __init__(
        self,
        percent: int = 50,
        muted: bool = False,
        *,
        fail: bool = False,
    ) -> None:
        self._reading = VolumeReading(percent, muted)
        self._fail = fail
        self.last_set: tuple[int, bool] | None = None

    def read(self) -> VolumeReading | None:
        if self._fail:
            return None
        return self._reading

    def set_volume(self, percent: int, muted: bool) -> bool:
        if self._fail:
            return False
        self.last_set = (percent, muted)
        return True


# ---------------------------------------------------------------------------
# volume_up
# ---------------------------------------------------------------------------


def test_volume_up_increases_by_step() -> None:
    stub = _StubVolume(percent=50)
    actions = Win32WindowsActions(stub)

    reply = actions.volume_up()

    assert stub.last_set == (50 + _VOLUME_STEP, False)
    assert str(50 + _VOLUME_STEP) in reply


def test_volume_up_clamps_at_100() -> None:
    stub = _StubVolume(percent=95)
    actions = Win32WindowsActions(stub)

    actions.volume_up()

    result = stub.last_set
    assert result is not None
    percent, _ = result
    assert percent == 100


def test_volume_up_always_unmutes() -> None:
    stub = _StubVolume(percent=40, muted=True)
    actions = Win32WindowsActions(stub)

    actions.volume_up()

    result = stub.last_set
    assert result is not None
    _, muted = result
    assert muted is False


def test_volume_up_read_failure_returns_error() -> None:
    stub = _StubVolume(fail=True)
    actions = Win32WindowsActions(stub)

    reply = actions.volume_up()

    assert stub.last_set is None
    assert reply


# ---------------------------------------------------------------------------
# volume_down
# ---------------------------------------------------------------------------


def test_volume_down_decreases_by_step() -> None:
    stub = _StubVolume(percent=50)
    actions = Win32WindowsActions(stub)

    reply = actions.volume_down()

    assert stub.last_set == (50 - _VOLUME_STEP, False)
    assert str(50 - _VOLUME_STEP) in reply


def test_volume_down_clamps_at_0() -> None:
    stub = _StubVolume(percent=5)
    actions = Win32WindowsActions(stub)

    actions.volume_down()

    result = stub.last_set
    assert result is not None
    percent, _ = result
    assert percent == 0


def test_volume_down_preserves_muted_state() -> None:
    stub = _StubVolume(percent=50, muted=True)
    actions = Win32WindowsActions(stub)

    actions.volume_down()

    result = stub.last_set
    assert result is not None
    _, muted = result
    assert muted is True


# ---------------------------------------------------------------------------
# volume_set
# ---------------------------------------------------------------------------


def test_volume_set_exact_percent() -> None:
    stub = _StubVolume()
    actions = Win32WindowsActions(stub)

    reply = actions.volume_set(30)

    assert stub.last_set == (30, False)
    assert "30" in reply


def test_volume_set_zero() -> None:
    stub = _StubVolume()
    actions = Win32WindowsActions(stub)

    reply = actions.volume_set(0)

    assert stub.last_set == (0, False)
    assert "0" in reply


def test_volume_set_hundred() -> None:
    stub = _StubVolume()
    actions = Win32WindowsActions(stub)

    reply = actions.volume_set(100)

    assert stub.last_set == (100, False)
    assert "100" in reply


def test_volume_set_failure_returns_error() -> None:
    stub = _StubVolume(fail=True)
    actions = Win32WindowsActions(stub)

    reply = actions.volume_set(50)

    assert stub.last_set is None
    assert reply


# ---------------------------------------------------------------------------
# volume_mute / volume_unmute
# ---------------------------------------------------------------------------


def test_volume_mute_sets_muted_true() -> None:
    stub = _StubVolume(percent=60, muted=False)
    actions = Win32WindowsActions(stub)

    reply = actions.volume_mute()

    assert stub.last_set == (60, True)
    assert reply


def test_volume_unmute_sets_muted_false() -> None:
    stub = _StubVolume(percent=60, muted=True)
    actions = Win32WindowsActions(stub)

    reply = actions.volume_unmute()

    assert stub.last_set == (60, False)
    assert reply


def test_volume_mute_read_failure_returns_error() -> None:
    stub = _StubVolume(fail=True)
    actions = Win32WindowsActions(stub)

    reply = actions.volume_mute()

    assert stub.last_set is None
    assert reply


def test_volume_unmute_read_failure_returns_error() -> None:
    stub = _StubVolume(fail=True)
    actions = Win32WindowsActions(stub)

    reply = actions.volume_unmute()

    assert stub.last_set is None
    assert reply

# ---------------------------------------------------------------------------
# custom step, clamping & desktop actions
# ---------------------------------------------------------------------------


def test_volume_up_custom_step() -> None:
    stub = _StubVolume(percent=50)
    actions = Win32WindowsActions(stub)

    reply = actions.volume_up(15)

    assert stub.last_set == (65, False)
    assert "65" in reply


def test_volume_down_custom_step() -> None:
    stub = _StubVolume(percent=50)
    actions = Win32WindowsActions(stub)

    reply = actions.volume_down(20)

    assert stub.last_set == (30, False)
    assert "30" in reply


def test_volume_set_clamps_reply_to_0_100() -> None:
    stub = _StubVolume()
    actions = Win32WindowsActions(stub)

    reply_high = actions.volume_set(150)
    assert stub.last_set == (100, False)
    assert "100" in reply_high and "150" not in reply_high

    reply_low = actions.volume_set(-5)
    assert stub.last_set == (0, False)
    assert "0" in reply_low and "-5" not in reply_low


def test_desktop_actions_on_non_win32_return_notice(monkeypatch) -> None:
    import friday.windows_actions as mod

    monkeypatch.setattr(mod.sys, "platform", "linux")
    actions = Win32WindowsActions(_StubVolume())

    assert "Windows" in actions.minimize_all()
    assert "Windows" in actions.lock_pc()
    assert "Windows" in actions.open_settings()


def test_desktop_actions_win32_calls(monkeypatch) -> None:
    import types
    import friday.windows_actions as mod

    keys: list[tuple[int, int]] = []
    started: list[str] = []

    class _User32:
        def keybd_event(self, vk: int, _scan: int, flags: int, _extra: int) -> None:
            keys.append((vk, flags))

        def LockWorkStation(self) -> int:
            return 1

    monkeypatch.setattr(mod.sys, "platform", "win32")
    monkeypatch.setattr(mod, "ctypes", types.SimpleNamespace(windll=types.SimpleNamespace(user32=_User32())), raising=False)
    monkeypatch.setattr(mod.os, "startfile", started.append, raising=False)

    actions = Win32WindowsActions(_StubVolume())
    assert actions.minimize_all() == "Свернула."
    assert keys == [(0x5B, 0), (0x44, 0), (0x44, 0x0002), (0x5B, 0x0002)]
    assert actions.lock_pc() == "Блокирую."
    assert actions.open_settings() == "Открываю настройки."
    assert started == ["ms-settings:"]


def test_lock_pc_handles_false_return_from_win32(monkeypatch) -> None:
    import types
    import friday.windows_actions as mod

    class _User32:
        def LockWorkStation(self) -> int:
            return 0

    monkeypatch.setattr(mod.sys, "platform", "win32")
    monkeypatch.setattr(mod, "ctypes", types.SimpleNamespace(windll=types.SimpleNamespace(user32=_User32())), raising=False)

    actions = Win32WindowsActions(_StubVolume())
    assert actions.lock_pc() == "Не получилось заблокировать компьютер."


def test_volume_actions_fire_on_volume_changed_callback() -> None:
    events: list[tuple[int, bool]] = []
    stub = _StubVolume(percent=50, muted=False)
    actions = Win32WindowsActions(
        stub,
        on_volume_changed=lambda pct, muted: events.append((pct, muted)),
    )

    actions.volume_up()
    actions.volume_down()
    actions.volume_set(35)
    actions.volume_mute()
    actions.volume_unmute()

    assert events == [
        (60, False),
        (40, False),
        (35, False),
        (50, True),
        (50, False),
    ]


def test_volume_failure_does_not_fire_on_volume_changed_callback() -> None:
    events: list[tuple[int, bool]] = []
    actions = Win32WindowsActions(
        _StubVolume(fail=True),
        on_volume_changed=lambda pct, muted: events.append((pct, muted)),
    )

    actions.volume_up()
    actions.volume_set(30)
    actions.volume_mute()

    assert events == []
