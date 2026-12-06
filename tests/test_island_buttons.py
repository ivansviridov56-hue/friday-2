"""The player buttons of the island panel: layout, icons, hover and the wiring."""

from __future__ import annotations

from pathlib import Path

from friday.island_buttons import (
    BUTTON_CY,
    BUTTON_D,
    BUTTONS,
    HOVER_SECONDS,
    ButtonState,
    button_at,
    button_center,
    button_icons,
    toggle_path,
)
from friday.island_model import CAP_H, IslandModel
from friday.island_panel import PANEL_H, PANEL_W
from friday.island_player import (
    BAR_H,
    BAR_Y,
    COVER_SIZE,
    COVER_TOP,
    TEXT_LEFT,
    TEXT_RIGHT,
    TIME_PX,
    TIME_Y,
)
from friday.island_track import NO_TRACK, TrackInfo

ROOT = Path(__file__).resolve().parent.parent
QML = (ROOT / "friday" / "ui" / "island.qml").read_text(encoding="utf-8")
QUICK = (ROOT / "friday" / "island_quick.py").read_text(encoding="utf-8")
ORIGIN = (960.0, CAP_H / 2)  # the centre of the collapsed island on the screen
TRACK = TrackInfo("Song", "Artist", True, 1.0, 100.0)


def make(track: TrackInfo = TRACK, seconds: float = 1.0) -> IslandModel:
    model = IslandModel(lambda text: (len(text) * 7.0, 16.0), 16.0, eye_seed=1)
    model.set_track(track, 0.0)
    model.set_panel(True)
    run(model, seconds)
    return model


def run(model: IslandModel, seconds: float) -> None:
    for step in range(int(seconds / 0.02)):
        model.tick(0.02, step * 0.02)


def on_screen(index: int) -> tuple[float, float]:
    x, y = button_center(index)
    return ORIGIN[0] - PANEL_W / 2 + x, y


def test_the_row_is_centred_in_the_text_column() -> None:
    xs = [button_center(i)[0] for i in range(len(BUTTONS))]
    assert xs[1] == (TEXT_LEFT + PANEL_W - TEXT_RIGHT) / 2
    assert xs[1] - xs[0] == xs[2] - xs[1] >= BUTTON_D


def test_the_row_fits_under_the_times_and_beside_the_cover() -> None:
    top = BUTTON_CY - BUTTON_D / 2
    assert top >= TIME_Y + TIME_PX * 1.4
    assert top > BAR_Y + BAR_H
    assert BUTTON_CY + BUTTON_D / 2 <= COVER_SIZE
    assert COVER_TOP + COVER_SIZE <= PANEL_H


def test_a_point_finds_its_button_only_inside_the_circle() -> None:
    for index in range(len(BUTTONS)):
        x, y = button_center(index)
        assert button_at(x, y) == index
        assert button_at(x, y + BUTTON_D / 2 - 1) == index
        assert button_at(x, y + BUTTON_D / 2 + 1) is None
        assert button_at(x + 14, y + 14) is None  # the corner of the square


def test_the_middle_icon_runs_between_pause_and_play() -> None:
    assert toggle_path(0.0) != toggle_path(1.0)
    assert toggle_path(0.5) not in (toggle_path(0.0), toggle_path(1.0))
    assert toggle_path(-1) == toggle_path(0.0) and toggle_path(5) == toggle_path(1.0)
    assert button_icons(1.0)[0] == button_icons(0.0)[0]
    # four points in each of the two shapes, always the same count
    assert toggle_path(0.3).count("L") == toggle_path(1.0).count("L") == 6


def test_the_icon_follows_playback_smoothly() -> None:
    model = make(TrackInfo("Song", "Artist", False, 1.0, 100.0))
    play = model.button_icons[1]
    model.set_track(TrackInfo("Song", "Artist", True, 1.0, 100.0), 1.0)
    model.tick(0.1, 1.0)
    halfway = model.button_icons[1]
    run(model, 0.5)
    assert len({play, halfway, model.button_icons[1]}) == 3
    assert model.button_icons[1] == toggle_path(1.0)


def test_the_circle_fades_in_and_out() -> None:
    hover = ButtonState()
    hover.point(2)
    hover.tick(HOVER_SECONDS / 2)
    assert 0.0 < hover.blends[2] < 1.0
    hover.tick(HOVER_SECONDS)
    assert hover.blends == [0.0, 0.0, 1.0]
    hover.point(None)
    hover.tick(HOVER_SECONDS)
    assert hover.blends == [0.0, 0.0, 0.0]


def test_the_open_panel_lights_the_button_under_the_cursor() -> None:
    model = make()
    model.point_buttons(*on_screen(0), *ORIGIN)
    run(model, 0.5)
    assert model.button_hover == [1.0, 0.0, 0.0]


def test_nothing_lights_up_while_the_panel_is_still_opening() -> None:
    model = make(seconds=0.2)
    model.point_buttons(*on_screen(1), *ORIGIN)
    model.tick(0.02, 1.0)
    assert model.button_hover == [0.0, 0.0, 0.0]


def test_without_a_track_there_is_nothing_to_point_at() -> None:
    model = make(NO_TRACK)
    model.point_buttons(*on_screen(1), *ORIGIN)
    run(model, 0.5)
    assert model.button_hover == [0.0, 0.0, 0.0]


def test_closing_the_panel_drops_the_circle() -> None:
    model = make()
    model.point_buttons(*on_screen(1), *ORIGIN)
    run(model, 0.5)
    model.set_panel(False)
    run(model, 0.5)
    assert model.button_hover == [0.0, 0.0, 0.0]


def test_the_page_draws_the_buttons_from_the_backend() -> None:
    for name in ("buttonLayout", "buttonIcons", "buttonHover", "buttonPress"):
        assert f"backend.{name}" in QML
        assert f"def {name}(" in QUICK
    assert "self._update_buttons()" in QUICK
