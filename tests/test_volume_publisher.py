"""Tests for VolumePublisher polling and queued key actions."""

from __future__ import annotations

from friday.ui_events import (
    IslandVolumeChanged,
    UiEvent,
    UiEventBus,
    VolumeIndicatorTriggered,
)
from friday.volume_control import VolumeReading
from friday.volume_publisher import VolumePublisher


class FakeVolumeController:
    def __init__(self, initial: VolumeReading | None = VolumeReading(50, False)) -> None:
        self.reading = initial
        self.writes: list[tuple[int, bool]] = []
        self.closed = False

    def read(self) -> VolumeReading | None:
        return self.reading

    def set_volume(self, percent: int, muted: bool) -> bool:
        self.writes.append((percent, muted))
        self.reading = VolumeReading(percent, muted)
        return True

    def close(self) -> None:
        self.closed = True


def test_initial_poll_does_not_emit_but_subsequent_changes_do() -> None:
    bus = UiEventBus()
    events: list[UiEvent] = []
    bus.subscribe(events.append)
    ctrl = FakeVolumeController(VolumeReading(40, False))
    pub = VolumePublisher(bus, ctrl, enabled=True)

    pub.poll_once()
    assert events == []

    ctrl.reading = VolumeReading(46, False)
    pub.poll_once()
    assert events == [VolumeIndicatorTriggered(46, False)]

    ctrl.reading = VolumeReading(46, True)
    pub.poll_once()
    assert events == [
        VolumeIndicatorTriggered(46, False),
        VolumeIndicatorTriggered(46, True),
    ]


def test_queued_actions_update_controller_and_emit() -> None:
    bus = UiEventBus()
    events: list[UiEvent] = []
    bus.subscribe(events.append)
    ctrl = FakeVolumeController(VolumeReading(40, False))
    pub = VolumePublisher(bus, ctrl, enabled=True)
    pub.poll_once()

    pub.enqueue("up")
    pub.enqueue("up")
    pub.poll_once()
    assert ctrl.writes == [(44, False)]
    assert events == [VolumeIndicatorTriggered(44, False)]

    pub.enqueue("mute")
    pub.poll_once()
    assert ctrl.writes[-1] == (44, True)
    assert events[-1] == VolumeIndicatorTriggered(44, True)


def test_disabled_indicator_still_applies_key_steps_without_emitting() -> None:
    bus = UiEventBus()
    events: list[UiEvent] = []
    bus.subscribe(events.append)
    ctrl = FakeVolumeController(VolumeReading(50, False))
    pub = VolumePublisher(bus, ctrl, enabled=False)
    pub.poll_once()

    pub.enqueue("down")
    pub.poll_once()
    assert ctrl.writes == [(48, False)]
    assert events == []

    pub.on_event(IslandVolumeChanged(True))
    ctrl.reading = VolumeReading(60, False)
    pub.poll_once()
    assert events == [VolumeIndicatorTriggered(60, False)]
