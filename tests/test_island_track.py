"""44c-1: the track reaches the island panel (event, stdin line, model)."""

from __future__ import annotations

import base64

from friday.island_bridge import IslandBridge
from friday.island_model import IslandModel
from friday.island_process import IslandProcess
from friday.island_track import (
    NO_TRACK,
    TrackInfo,
    format_track_arg,
    parse_track_arg,
    position_after,
)
from friday.ui_events import TrackChanged, UiEventBus
from tests.test_island_bridge import FakeIsland
from tests.test_island_process import FakeProc

TRACK = TrackInfo("Звезда по имени Солнце", "Кино", True, 83.4, 225.0)


def test_a_track_survives_the_stdin_line() -> None:
    parsed = parse_track_arg(format_track_arg(TRACK))
    assert parsed == TrackInfo(TRACK.title, TRACK.artist, True, 83.4, 225.0)


def test_no_track_is_a_dash_and_comes_back_as_no_track() -> None:
    assert format_track_arg(NO_TRACK) == "-"
    assert parse_track_arg("-") == NO_TRACK
    assert not NO_TRACK.present and TRACK.present


def test_an_empty_artist_is_allowed_but_an_empty_title_is_not() -> None:
    assert parse_track_arg(format_track_arg(TrackInfo("Song", "", False, 0, 10))) is not None
    bad = f"1 0.0 10.0 - {base64.b64encode(b'a').decode()}"
    assert parse_track_arg(bad) is None


def test_broken_lines_are_refused() -> None:
    b64 = base64.b64encode(b"x").decode()
    for arg in (
        "",
        "1 2 3",
        f"2 1.0 5.0 {b64} {b64}",  # bad playing flag
        f"1 abc 5.0 {b64} {b64}",
        f"1 nan 5.0 {b64} {b64}",
        f"1 -1.0 5.0 {b64} {b64}",
        f"1 1.0 5.0 !!! {b64}",
        f"1 1.0 5.0 {'A' * 2000} {b64}",
    ):
        assert parse_track_arg(arg) is None, arg


def test_long_texts_are_cut_before_sending() -> None:
    arg = format_track_arg(TrackInfo("т" * 500, "а" * 500, True, 0, 1))
    parsed = parse_track_arg(arg)
    assert parsed is not None and len(parsed.title) == 200 and len(parsed.artist) == 200


def test_position_runs_only_while_playing_and_stops_at_the_end() -> None:
    assert position_after(TRACK, 10.0) == 93.4
    assert position_after(TRACK, 1000.0) == 225.0
    paused = TrackInfo("S", "A", False, 50.0, 100.0)
    assert position_after(paused, 30.0) == 50.0
    assert position_after(TrackInfo("S", "A", True, 5.0, 0.0), 2.0) == 7.0  # no duration
    assert position_after(TRACK, -5.0) == 83.4


def test_the_model_keeps_the_track_and_runs_its_position() -> None:
    model = IslandModel(lambda text: (len(text) * 7.0, 16.0), 16.0, eye_seed=1)
    assert model.track == NO_TRACK
    model.set_track(TRACK, 100.0)
    assert model.track == TRACK
    assert model.track_position(104.0) == 87.4
    model.set_track(NO_TRACK, 110.0)
    assert not model.track.present


def test_the_process_sends_the_track_line_without_plain_text() -> None:
    proc = FakeProc()
    island = IslandProcess(spawn=lambda: proc)
    island.start()
    island.set_track(TRACK)
    (line,) = proc.stdin.lines
    assert line.startswith("track 1 83.4 225.0 ")
    assert TRACK.title not in line and TRACK.artist not in line
    assert parse_track_arg(line.removeprefix("track ").strip()) == TRACK


class TrackIsland(FakeIsland):
    def __init__(self) -> None:
        super().__init__()
        self.tracks: list[TrackInfo] = []

    def set_track(self, track: TrackInfo) -> None:
        self.tracks.append(track)


def test_the_bridge_forwards_the_track_event() -> None:
    bus = UiEventBus()
    island = TrackIsland()
    IslandBridge(bus, island).start()
    bus.publish(TrackChanged("Song", "Artist", False, 12.0, 200.0))
    assert island.tracks == [TrackInfo("Song", "Artist", False, 12.0, 200.0)]
