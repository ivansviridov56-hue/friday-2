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