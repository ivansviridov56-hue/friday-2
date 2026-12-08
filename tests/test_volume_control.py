"""Tests for master volume step math and clamping."""

from __future__ import annotations

from friday.volume_control import VolumeReading, clamp_percent, step_volume


def test_clamp_percent() -> None:
    assert clamp_percent(-5) == 0
    assert clamp_percent(0) == 0
    assert clamp_percent(42) == 42
    assert clamp_percent(150) == 100


def test_step_volume_up_down_and_unmute() -> None:
    assert step_volume(VolumeReading(40, False), "up") == VolumeReading(42, False)
    assert step_volume(VolumeReading(40, False), "down") == VolumeReading(38, False)
    assert step_volume(VolumeReading(99, False), "up") == VolumeReading(100, False)
    assert step_volume(VolumeReading(1, False), "down") == VolumeReading(0, False)
    # Volume up/down unmutes automatically
    assert step_volume(VolumeReading(30, True), "up") == VolumeReading(32, False)
    assert step_volume(VolumeReading(30, True), "down") == VolumeReading(28, False)


def test_step_volume_mute_toggles_preserving_percent() -> None:
    assert step_volume(VolumeReading(64, False), "mute") == VolumeReading(64, True)
    assert step_volume(VolumeReading(64, True), "mute") == VolumeReading(64, False)
    assert step_volume(VolumeReading(64, False), "other") is None
