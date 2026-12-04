from __future__ import annotations

import pytest

from friday.lyrics_lrc import LyricLine
from friday.lyrics_publisher import EMPTY_FRAME, LyricsPublisher, MusicSample
from friday.lyrics_source import LyricsResult, LyricsStatus
from friday.track_position import TimelineSnapshot
from friday.ui_events import LyricsFrameChanged, UiEventBus

LINES = (LyricLine(10.0, "a"), LyricLine(20.0, "b"))
OTHER = (LyricLine(5.0, "x"),)


class Clock:
    def __init__(self, now: float = 1000.0) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now


def _sample(title="Song", artist="Band", position=0.0, playing=True, at=1000.0):
    snap = TimelineSnapshot(
        position=position, updated_at=at, duration=200.0, playing=playing
    )
    return MusicSample(title, artist, snap)


class FakeMusic:
    def __init__(self, value=None) -> None:
        self.value = value
        self.error = False

    def sample(self):
        if self.error:
            raise RuntimeError("smtc down")
        return self.value


class FakeLyrics:
    def __init__(self, status=LyricsStatus.FOUND) -> None:
        self.status = status
        self.calls: list[tuple[str, str]] = []
        self.crash = False
        self.by_title = {"Song": LINES, "Other": OTHER}

    def find(self, title, artist=""):
        self.calls.append((title, artist))
        if self.crash:
            raise RuntimeError("boom")
        if self.status is not LyricsStatus.FOUND:
            return LyricsResult(self.status)
        lines = self.by_title.get(title, ())
        if not lines:
            return LyricsResult(LyricsStatus.NO_LYRICS)
        return LyricsResult(LyricsStatus.FOUND, tuple(lines))


def _make(music, lyrics, clock, spawn=lambda job: job()):
    bus = UiEventBus()
    events: list[LyricsFrameChanged] = []
    bus.subscribe(
        lambda e: events.append(e) if isinstance(e, LyricsFrameChanged) else None
    )
    publisher = LyricsPublisher(bus, music, lyrics, clock=clock, spawn=spawn)
    return publisher, events


def test_no_music_publishes_empty_once() -> None:
    pub, events = _make(FakeMusic(None), FakeLyrics(), Clock())
    pub.refresh()
    pub.tick()
    pub.tick()
    assert events == [EMPTY_FRAME]


def test_lyrics_follow_the_track_position() -> None:
    clock = Clock()
    pub, events = _make(FakeMusic(_sample()), FakeLyrics(), clock)
    pub.refresh()
    for now in (1000.0, 1011.0, 1021.0):
        clock.now = now
        pub.tick()
    assert events == [
        LyricsFrameChanged(-1, "", "a"),
        LyricsFrameChanged(0, "a", "b"),
        LyricsFrameChanged(1, "b", ""),
    ]


def test_the_same_frame_is_published_once() -> None:
    pub, events = _make(FakeMusic(_sample()), FakeLyrics(), Clock())
    pub.refresh()
    pub.tick()
    pub.tick()
    assert len(events) == 1


def test_nothing_is_shown_until_the_lyrics_are_loaded() -> None:
    jobs: list = []
    lyrics = FakeLyrics()
    pub, events = _make(FakeMusic(_sample()), lyrics, Clock(), spawn=jobs.append)
    pub.refresh()
    pub.tick()
    assert events == [EMPTY_FRAME]
    assert lyrics.calls == []
    jobs[0]()
    pub.tick()
    assert events[-1] == LyricsFrameChanged(-1, "", "a")


def test_track_without_lyrics_shows_the_name_for_a_moment() -> None:
    clock = Clock()
    lyrics = FakeLyrics(LyricsStatus.NO_LYRICS)
    pub, events = _make(FakeMusic(_sample()), lyrics, clock)
    pub.refresh()
    pub.tick()
    clock.now = 1003.9
    pub.tick()
    clock.now = 1004.1
    pub.tick()
    assert events == [LyricsFrameChanged(0, "Band — Song", ""), EMPTY_FRAME]


def test_intro_is_the_title_alone_when_the_artist_is_unknown() -> None:
    music = FakeMusic(_sample(artist=""))
    pub, events = _make(music, FakeLyrics(LyricsStatus.NO_LYRICS), Clock())
    pub.refresh()
    pub.tick()
    assert events == [LyricsFrameChanged(0, "Song", "")]


def test_no_intro_when_the_track_is_far_in() -> None:
    music = FakeMusic(_sample(position=100.0))
    pub, events = _make(music, FakeLyrics(LyricsStatus.NO_LYRICS), Clock())
    pub.refresh()
    pub.tick()
    assert events == [EMPTY_FRAME]


@pytest.mark.parametrize("status", [LyricsStatus.ERROR, LyricsStatus.NO_TOKEN])
def test_failed_lookups_also_show_the_name(status) -> None:
    pub, events = _make(FakeMusic(_sample()), FakeLyrics(status), Clock())
    pub.refresh()
    pub.tick()
    assert events == [LyricsFrameChanged(0, "Band — Song", "")]


def test_pause_keeps_the_line_for_a_moment_then_clears() -> None:
    clock = Clock()
    music = FakeMusic(_sample(position=12.0, playing=False))
    pub, events = _make(music, FakeLyrics(), clock)
    pub.refresh()
    pub.tick()
    clock.now = 1002.9
    pub.tick()
    clock.now = 1003.1
    pub.tick()
    assert events == [LyricsFrameChanged(0, "a", "b"), EMPTY_FRAME]


def test_resume_continues_on_the_right_line() -> None:
    clock = Clock()
    music = FakeMusic(_sample(position=12.0, playing=False))
    lyrics = FakeLyrics()
    pub, events = _make(music, lyrics, clock)
    pub.refresh()
    pub.tick()
    clock.now = 1003.1
    pub.tick()
    music.value = _sample(position=22.0, playing=True, at=1010.0)
    clock.now = 1010.0
    pub.refresh()
    pub.tick()
    assert events[-1] == LyricsFrameChanged(1, "b", "")
    assert len(lyrics.calls) == 1


def test_a_new_track_loads_its_own_lyrics() -> None:
    lyrics = FakeLyrics()
    music = FakeMusic(_sample())
    pub, events = _make(music, lyrics, Clock())
    pub.refresh()
    pub.tick()
    music.value = _sample(title="Other")
    pub.refresh()
    pub.tick()
    assert lyrics.calls == [("Song", "Band"), ("Other", "Band")]
    assert events[-1] == LyricsFrameChanged(-1, "", "x")


def test_a_late_result_of_an_old_track_is_ignored() -> None:
    jobs: list = []
    music = FakeMusic(_sample())
    pub, events = _make(music, FakeLyrics(), Clock(), spawn=jobs.append)
    pub.refresh()
    music.value = _sample(title="Other")
    pub.refresh()
    jobs[0]()
    pub.tick()
    assert events == [EMPTY_FRAME]
    jobs[1]()
    pub.tick()
    assert events[-1] == LyricsFrameChanged(-1, "", "x")


def test_closing_music_clears_the_frame() -> None:
    lyrics = FakeLyrics()
    music = FakeMusic(_sample())
    pub, events = _make(music, lyrics, Clock())
    pub.refresh()
    pub.tick()
    music.value = None
    pub.refresh()
    pub.tick()
    music.value = _sample()
    pub.refresh()
    pub.tick()
    assert events == [
        LyricsFrameChanged(-1, "", "a"),
        EMPTY_FRAME,
        LyricsFrameChanged(-1, "", "a"),
    ]
    assert len(lyrics.calls) == 2


def test_a_failing_music_poll_keeps_the_last_state() -> None:
    clock = Clock()
    music = FakeMusic(_sample())
    pub, events = _make(music, FakeLyrics(), clock)
    pub.refresh()
    music.error = True
    pub.refresh()
    clock.now = 1011.0
    pub.tick()
    assert events[-1] == LyricsFrameChanged(0, "a", "b")


def test_a_loader_crash_counts_as_no_lyrics() -> None:
    lyrics = FakeLyrics()
    lyrics.crash = True
    pub, events = _make(FakeMusic(_sample()), lyrics, Clock())
    pub.refresh()
    pub.tick()
    assert events == [LyricsFrameChanged(0, "Band — Song", "")]


def test_start_and_close_run_the_loop_in_a_thread() -> None:
    bus = UiEventBus()
    events: list[object] = []
    bus.subscribe(events.append)
    pub = LyricsPublisher(
        bus,
        FakeMusic(None),
        FakeLyrics(),
        tick_seconds=0.01,
        refresh_seconds=0.05,
    )
    pub.start()
    pub.close()
    assert events == [EMPTY_FRAME]
