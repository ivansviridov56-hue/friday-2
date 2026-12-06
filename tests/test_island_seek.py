"""Seeking by a click on the bar: zone, position, lines and the hold (pure logic)."""

import math

from friday.island_model import CAP_H, IslandModel
from friday.island_panel import PANEL_W
from friday.island_player import BAR_H
from friday.island_process import IslandProcess
from friday.island_seek import (
    BAR_LEFT,
    BAR_RIGHT,
    BAR_TOP,
    CONFIRM_TOLERANCE,
    HOLD_SECONDS,
    HOVER_BAR_H,
    HOVER_SECONDS,
    ZONE_PAD,
    SeekClick,
    SeekHold,
    bar_geometry,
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


# ---- the click itself, the model and the reader (44e-4b) ----


ORIGIN = (960.0, CAP_H / 2)
MID = (BAR_LEFT + BAR_RIGHT) / 2


def test_a_seek_click_counts_on_release_inside_the_zone() -> None:
    click = SeekClick()
    click.point(MID)
    assert click.hover
    assert click.press(True) is None
    assert click.press(True) is None
    click.point(MID + 20)  # the cursor moved a little, still in the zone
    assert click.press(False) == MID + 20
    assert click.press(False) is None


def test_leaving_the_zone_or_pressing_elsewhere_clicks_nothing() -> None:
    click = SeekClick()
    click.point(MID)
    click.press(True)
    click.point(None)
    assert click.press(False) is None
    click.point(None)
    click.press(True)
    click.point(MID)  # a press that started outside, released inside
    assert click.press(False) is None
    assert click.hover


def _open_model(track: TrackInfo) -> IslandModel:
    model = IslandModel(lambda text: (len(text) * 7.0, 16.0), 16.0, eye_seed=1)
    model.set_track(track, 0.0)
    model.set_panel(True)
    for step in range(50):
        model.tick(0.02, step * 0.02)
    return model


def _point(model: IslandModel, x: float, y: float) -> None:
    model.point_buttons(ORIGIN[0] - PANEL_W / 2 + x, y, *ORIGIN)


def test_the_open_panel_turns_a_click_on_the_bar_into_seconds() -> None:
    model = _open_model(TrackInfo("Song", "Artist", True, 1.0, 200.0))
    _point(model, MID, BAR_TOP)
    assert model.seek_hover
    assert model.press_seek(True) is None
    assert model.press_seek(False) == 100.0


def test_a_remembered_track_cannot_be_sought() -> None:
    model = _open_model(TrackInfo("Song", "Artist", False, 1.0, 200.0, live=False))
    _point(model, MID, BAR_TOP)
    assert not model.seek_hover
    model.press_seek(True)
    assert model.press_seek(False) is None


def test_a_track_of_unknown_length_cannot_be_sought() -> None:
    model = _open_model(TrackInfo("Song", "Artist", True, 1.0, 0.0))
    _point(model, MID, BAR_TOP)
    assert not model.seek_hover


class _Proc:
    def __init__(self, *lines: str) -> None:
        self.stdout = [line + "\n" for line in lines]


def test_the_reader_hands_the_clicked_place_to_the_handler() -> None:
    island = IslandProcess()
    got: list[float] = []
    island.set_seek_handler(got.append)
    island._read(_Proc("ready", format_seek_line(87.9), "panel seek nan"))
    assert got == [87.9]


def test_a_failing_seek_handler_does_not_stop_the_reader() -> None:
    island = IslandProcess()
    got: list[float] = []

    def handler(seconds: float) -> None:
        got.append(seconds)
        raise RuntimeError("boom")

    island.set_seek_handler(handler)
    island._read(_Proc(format_seek_line(1.0), format_seek_line(2.0)))
    assert got == [1.0, 2.0]


# ---- the hover look (44e-4d) ----

def test_the_bar_keeps_its_centre_while_it_thickens() -> None:
    assert bar_geometry(0.0) == (0.0, BAR_H)
    shift, height = bar_geometry(1.0)
    assert height == HOVER_BAR_H
    assert shift + height / 2 == BAR_H / 2  # the same centre line
    assert bar_geometry(5.0) == bar_geometry(1.0)  # clamped
    assert bar_geometry(-1.0) == bar_geometry(0.0)


def test_the_hover_blend_comes_and_goes_with_the_cursor() -> None:
    click = SeekClick()
    assert click.blend == 0.0
    click.point(MID)
    click.tick(HOVER_SECONDS / 2)
    assert 0.0 < click.blend < 1.0
    click.tick(HOVER_SECONDS)
    assert click.blend == 1.0
    click.point(None)
    click.tick(HOVER_SECONDS * 2)
    assert click.blend == 0.0


def test_the_model_thickens_the_bar_on_hover_only_for_a_seekable_track() -> None:
    model = _open_model(TrackInfo("Song", "Artist", True, 1.0, 200.0))
    assert model.seek_bar == [0.0, float(BAR_H)]
    _point(model, MID, BAR_TOP)
    model.tick(0.02, 2.0)
    for step in range(20):
        model.tick(0.02, 2.0 + step * 0.02)
    assert model.seek_bar[1] == HOVER_BAR_H
    off = _open_model(TrackInfo("Song", "Artist", False, 1.0, 200.0, live=False))
    _point(off, MID, BAR_TOP)
    for step in range(20):
        off.tick(0.02, 2.0 + step * 0.02)
    assert off.seek_bar == [0.0, float(BAR_H)]
