"""Seeking by a click on the bar: zone, position, lines and the hold (pure logic)."""

import math

from friday.island_seek import (
    BAR_LEFT,
    BAR_RIGHT,
    BAR_TOP,
    CONFIRM_TOLERANCE,
    HOLD_SECONDS,
    ZONE_PAD,
    SeekHold,
    format_seek_line,
    in_zone,
    parse_seek_line,
    seek_position,
    seekable,
)
from friday.island_track import NO_TRACK, TrackInfo

TRACK = TrackInfo("Title", "Artist", True, 10.0, 200.0)


def test_the_bar_spans_the_text_column_inside_the_panel() -> None:
    assert 0 < BAR_LEFT < BAR_RIGHT <= 460


def test_the_zone_is_wider_than_the_bar_and_has_edges() -> None:
    mid = (BAR_LEFT + BAR_RIGHT) / 2
    assert in_zone(mid, BAR_TOP)
    assert in_zone(mid, BAR_TOP - ZONE_PAD)
    assert in_zone(mid, BAR_TOP + ZONE_PAD)
    assert not in_zone(mid, BAR_TOP - ZONE_PAD - 1)
    assert not in_zone(mid, BAR_TOP + ZONE_PAD + 1)
    assert not in_zone(BAR_LEFT - 1, BAR_TOP)
    assert not in_zone(BAR_RIGHT + 1, BAR_TOP)


def test_a_click_gives_the_matching_place_of_the_track() -> None:
    assert seek_position(BAR_LEFT, 200.0) == 0.0
    assert seek_position(BAR_RIGHT, 200.0) == 200.0
    assert math.isclose(seek_position((BAR_LEFT + BAR_RIGHT) / 2, 200.0), 100.0)


def test_a_click_outside_the_bar_ends_stay_on_the_ends() -> None:
    assert seek_position(BAR_LEFT - 50, 200.0) == 0.0
    assert seek_position(BAR_RIGHT + 50, 200.0) == 200.0
    assert seek_position(BAR_LEFT + 10, 0.0) == 0.0


def test_only_a_live_track_of_known_length_can_be_sought() -> None:
    assert seekable(TRACK)
    assert not seekable(NO_TRACK)
    assert not seekable(TrackInfo("T", "A", True, 1.0, 0.0))
    assert not seekable(TrackInfo("T", "A", False, 1.0, 200.0, live=False))


def test_the_line_round_trips() -> None:
    assert format_seek_line(87.94) == "panel seek 87.9"
    assert parse_seek_line("panel seek 87.9") == 87.9
    assert format_seek_line(-3.0) == "panel seek 0.0"


def test_bad_lines_are_not_a_seek() -> None:
    for line in ("panel button next", "panel seek", "panel seek x", "panel seek -1",
                 "panel seek nan", "panel seek inf", "seek 5"):
        assert parse_seek_line(line) is None


def test_without_a_hold_the_reading_is_shown() -> None:
    assert SeekHold().position(12.0, 5.0, True) == 12.0


def test_the_hold_shows_the_target_running_on_until_music_confirms() -> None:
    hold = SeekHold()
    hold.start(100.0, now=10.0)
    assert hold.active
    assert hold.position(40.0, 10.4, True) == 100.4  # the old reading is ignored
    assert hold.active
    assert hold.position(101.0, 11.0, True) == 101.0  # confirmed: Music's reading again
    assert not hold.active


def test_the_hold_stands_still_on_pause() -> None:
    hold = SeekHold()
    hold.start(100.0, now=10.0)
    assert hold.position(40.0, 11.0, False) == 100.0


def test_the_hold_gives_up_after_its_time() -> None:
    hold = SeekHold()
    hold.start(100.0, now=10.0)
    assert hold.position(40.0, 10.0 + HOLD_SECONDS, True) == 40.0
    assert not hold.active


def test_the_confirmation_has_a_tolerance_and_a_clear() -> None:
    hold = SeekHold()
    hold.start(100.0, now=0.0)
    assert hold.position(100.0 + CONFIRM_TOLERANCE, 0.0, True) == 100.0 + CONFIRM_TOLERANCE
    hold.start(100.0, now=0.0)
    hold.clear()
    assert hold.position(5.0, 0.1, True) == 5.0
