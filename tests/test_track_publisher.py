"""44c-1: the track publisher sends only what changed."""

from __future__ import annotations

import threading

from friday.lyrics_publisher import MusicSample
from friday.track_position import TimelineSnapshot
from friday.track_publisher import GONE_AFTER, RESEND_SECONDS, TrackPublisher
from friday.ui_events import TrackChanged, UiEventBus


class Source:
    def __init__(self) -> None:
        self.sample_now: MusicSample | None = None
        self.fail = False

    def sample(self) -> MusicSample | None:
        if self.fail:
            raise RuntimeError("smtc broke")
        return self.sample_now


def playing(title: str = "Song", position: float = 10.0, at: float = 1000.0, **kw):
    snap = TimelineSnapshot(position, at, kw.get("duration", 200.0), kw.get("playing", True))
    return MusicSample(title, "Artist", snap)


def make():
    bus = UiEventBus()
    events: list[TrackChanged] = []
    bus.subscribe(lambda e: events.append(e) if isinstance(e, TrackChanged) else None)
    source = Source()
    clock = [1000.0]
    pub = TrackPublisher(bus, source, clock=lambda: clock[0])
    return pub, source, clock, events


def test_the_first_poll_publishes_the_track_with_its_current_position() -> None:
    pub, source, clock, events = make()
    source.sample_now = playing(position=10.0, at=1000.0)
    clock[0] = 1003.0
    pub.poll_once()
    assert events == [TrackChanged("Song", "Artist", True, 13.0, 200.0)]


def test_a_steadily_playing_track_is_not_repeated_until_the_resend_time() -> None:
    pub, source, clock, events = make()
    source.sample_now = playing()
    pub.poll_once()
    for _ in range(3):
        clock[0] += 1.0
        pub.poll_once()
    assert len(events) == 1
    clock[0] += RESEND_SECONDS
    pub.poll_once()
    assert len(events) == 2


def test_pause_resume_new_track_and_seek_are_published() -> None:
    pub, source, clock, events = make()
    source.sample_now = playing(position=10.0, at=1000.0)
    pub.poll_once()
    clock[0] = 1001.0
    source.sample_now = playing(position=11.0, at=1001.0, playing=False)
    pub.poll_once()  # pause
    clock[0] = 1002.0
    source.sample_now = playing(position=11.0, at=1002.0)
    pub.poll_once()  # resume
    clock[0] = 1003.0
    source.sample_now = playing(position=90.0, at=1003.0)
    pub.poll_once()  # seek forward
    clock[0] = 1004.0
    source.sample_now = playing(title="Other", position=0.0, at=1004.0)
    pub.poll_once()  # next track
    assert [(e.title, e.playing, round(e.position)) for e in events] == [
        ("Song", True, 10),
        ("Song", False, 11),
        ("Song", True, 11),
        ("Song", True, 90),
        ("Other", True, 0),
    ]


def test_a_paused_track_does_not_drift_into_repeats() -> None:
    pub, source, clock, events = make()
    source.sample_now = playing(position=50.0, at=1000.0, playing=False)
    pub.poll_once()
    clock[0] += 3.0
    pub.poll_once()
    assert len(events) == 1


def test_with_nothing_ever_seen_the_empty_track_is_published_once() -> None:
    pub, _source, clock, events = make()
    pub.poll_once()
    clock[0] += 1.0
    pub.poll_once()
    assert [e.title for e in events] == [""]


def test_a_short_gap_between_tracks_publishes_nothing() -> None:
    pub, source, clock, events = make()
    source.sample_now = playing()
    pub.poll_once()
    source.sample_now = None
    clock[0] += 0.2
    pub.poll_once()
    clock[0] += GONE_AFTER - 0.5
    pub.poll_once()
    source.sample_now = playing(title="Previous", position=0.0, at=clock[0])
    pub.poll_once()
    assert [(e.title, e.live) for e in events] == [("Song", True), ("Previous", True)]


def test_closed_music_leaves_the_last_track_stopped_and_not_live() -> None:
    pub, source, clock, events = make()
    source.sample_now = playing(position=10.0, at=1000.0)
    pub.poll_once()
    clock[0] = 1003.0
    pub.poll_once()
    source.sample_now = None
    clock[0] = 1004.0
    pub.poll_once()
    clock[0] += GONE_AFTER
    pub.poll_once()
    clock[0] += 1.0
    pub.poll_once()
    assert events[-1] == TrackChanged("Song", "Artist", False, 14.0, 200.0, live=False)
    assert len(events) == 2


def test_a_failing_source_does_not_kill_the_publisher() -> None:
    pub, source, clock, events = make()
    source.fail = True
    pub.poll_once()
    pub.poll_once()
    source.fail = False
    source.sample_now = playing()
    pub.poll_once()
    assert len(events) == 1


def test_after_a_command_the_publisher_polls_often_for_a_while() -> None:
    pub, _source, clock, _events = make()
    assert pub.next_delay() == 1.0
    pub.refresh()
    assert pub.next_delay() < 0.5
    clock[0] += 2.5
    assert pub.next_delay() == 1.0


def test_a_refresh_wakes_the_running_publisher_and_close_stops_it() -> None:
    bus = UiEventBus()
    source = Source()
    got = threading.Event()
    bus.subscribe(lambda e: got.set() if getattr(e, "title", "") == "New" else None)
    pub = TrackPublisher(bus, source, interval=60.0, clock=lambda: 1000.0)
    pub.start()
    source.sample_now = playing("New")
    pub.refresh()
    assert got.wait(2.0)
    pub.close()
    assert not pub._thread.is_alive()
