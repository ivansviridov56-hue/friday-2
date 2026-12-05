"""The text part of the island player: clock format and the progress numbers."""

from __future__ import annotations

from friday.island_player import (
    ARTIST_Y,
    BAR_Y,
    COVER_SIZE,
    TIME_PX,
    TIME_Y,
    format_clock,
    progress_view,
)
from friday.island_track import TrackInfo


def test_clock_format() -> None:
    assert format_clock(0) == "0:00"
    assert format_clock(5.9) == "0:05"
    assert format_clock(83) == "1:23"
    assert format_clock(3599) == "59:59"
    assert format_clock(3723) == "1:02:03"


def test_bad_numbers_read_as_zero() -> None:
    assert format_clock(-4) == "0:00"
    assert format_clock(float("nan")) == "0:00"


def test_progress_with_a_known_length() -> None:
    track = TrackInfo("t", "a", True, 0.0, 225.0)
    assert progress_view(track, 83.0) == (83.0 / 225.0, "1:23", "3:45")


def test_progress_is_clamped() -> None:
    track = TrackInfo("t", "a", True, 0.0, 100.0)
    assert progress_view(track, 250.0)[0] == 1.0
    assert progress_view(track, -3.0)[0] == 0.0


def test_unknown_length_has_no_bar_and_no_total() -> None:
    track = TrackInfo("t", "a", True, 0.0, 0.0)
    assert progress_view(track, 61.0) == (-1.0, "1:01", "")


def test_the_text_column_fits_in_the_height_of_the_cover() -> None:
    assert 0 < ARTIST_Y < BAR_Y < TIME_Y
    assert TIME_Y + TIME_PX + 4 <= COVER_SIZE
