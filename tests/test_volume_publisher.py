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
    pub.poll_once()  # the first reading after switching on is only a baseline
    assert events == []
    ctrl.reading = VolumeReading(64, False)
    pub.poll_once()
    assert events == [VolumeIndicatorTriggered(64, False)]


def test_no_core_audio_polling_while_the_indicator_is_off() -> None:
    class Counting(FakeVolumeController):
        reads = 0

        def read(self) -> VolumeReading | None:
            self.reads += 1
            return super().read()

    ctrl = Counting(VolumeReading(50, False))
    pub = VolumePublisher(UiEventBus(), ctrl, enabled=False)
    for _ in range(5):
        pub.poll_once()
    assert ctrl.reads == 0


def test_volume_changed_while_off_is_not_shown_after_switching_on() -> None:
    bus = UiEventBus()
    events: list[UiEvent] = []
    bus.subscribe(events.append)
    ctrl = FakeVolumeController(VolumeReading(30, False))
    pub = VolumePublisher(bus, ctrl, enabled=True)
    pub.poll_once()
    pub.set_enabled(False)
    ctrl.reading = VolumeReading(80, False)
    pub.set_enabled(True)
    pub.poll_once()
    assert events == []


def test_publisher_reports_unhealthy_when_the_volume_cannot_be_read() -> None:
    ctrl = FakeVolumeController(None)
    pub = VolumePublisher(UiEventBus(), ctrl, enabled=True)
    assert pub.healthy is True
    pub.poll_once()
    assert pub.healthy is False
    ctrl.reading = VolumeReading(50, False)
    pub.poll_once()
    assert pub.healthy is True


def test_a_lost_key_press_marks_the_publisher_unhealthy() -> None:
    ctrl = FakeVolumeController(None)
    pub = VolumePublisher(UiEventBus(), ctrl, enabled=True)
    pub.enqueue("up")
    pub.poll_once()
    assert pub.healthy is False
