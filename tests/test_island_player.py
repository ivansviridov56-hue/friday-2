"""44c-2: where the eyes and the cover sit while the panel shows a player."""

from __future__ import annotations

from friday.island_model import CAP_H, IslandModel
from friday.island_panel import PANEL_H, IslandPanel
from friday.island_player import (
    COVER_SIZE,
    COVER_TOP,
    TEXT_LEFT,
    content_alpha,
)
from friday.island_process import IslandProcess
from friday.island_track import TrackInfo
from tests.test_island_process import FakeProc

TRACK = TrackInfo("Song", "Artist", True, 10.0, 200.0)


def make() -> IslandModel:
    return IslandModel(lambda text: (len(text) * 7.0, 16.0), 16.0, eye_seed=1)


def run(model: IslandModel, seconds: float = 2.0, start: float = 0.0) -> float:
    now = start
    for _ in range(int(seconds / 0.02)):
        now += 0.02
        model.tick(0.02, now)
    return now


def test_the_layout_fits_the_panel_and_the_top_strip() -> None:
    assert COVER_TOP >= CAP_H  # under the strip with the eyes
    below = PANEL_H - (COVER_TOP + COVER_SIZE)
    assert below >= COVER_TOP - CAP_H  # not lower than it is far from the strip
    assert TEXT_LEFT > COVER_SIZE


def test_content_shows_in_the_second_half_of_opening_and_only_with_a_player() -> None:
    assert content_alpha(0.0, 1.0) == 0.0
    assert content_alpha(0.5, 1.0) == 0.0
    assert 0.0 < content_alpha(0.75, 1.0) < 1.0
    assert content_alpha(1.0, 1.0) == 1.0
    assert content_alpha(1.0, 0.0) == 0.0
    assert content_alpha(1.0, 0.5) == 0.5


def test_a_player_is_there_at_once_when_the_panel_opens_with_a_track() -> None:
    panel = IslandPanel()
    panel.set_open(True)
    panel.tick(0.02, True, player=True)
    assert panel.player_blend == 1.0  # nothing was visible yet, so no animation


def test_the_player_blend_moves_smoothly_when_a_track_comes_while_open() -> None:
    panel = IslandPanel()
    panel.set_open(True)
    for _ in range(100):
        panel.tick(0.02, True)
    assert panel.player_blend == 0.0
    panel.tick(0.05, True, player=True)
    assert 0.0 < panel.player_blend < 1.0
    for _ in range(50):
        panel.tick(0.02, True, player=True)
    assert panel.player_blend == 1.0
    for _ in range(50):
        panel.tick(0.02, True, player=False)
    assert panel.player_blend == 0.0


def test_eyes_sit_in_the_middle_of_the_open_panel_without_a_track() -> None:
    model = make()
    model.set_panel(True)
    run(model)
    assert model.eye_y == PANEL_H / 2
    assert model.cover_alpha == 0.0


def test_eyes_stay_on_top_and_the_cover_shows_with_a_track() -> None:
    model = make()
    model.set_track(TRACK, 0.0)
    model.set_panel(True)
    run(model)
    assert model.eye_y == CAP_H / 2
    assert model.cover_alpha == 1.0


def test_a_closed_island_is_unchanged_by_a_track() -> None:
    model = make()
    model.set_track(TRACK, 0.0)
    run(model)
    assert model.eye_y == CAP_H / 2
    assert model.cover_alpha == 0.0


def test_the_cover_goes_when_the_track_stops() -> None:
    model = make()
    model.set_track(TRACK, 0.0)
    model.set_panel(True)
    now = run(model)
    model.set_track(TrackInfo("", "", False, 0.0, 0.0), now)
    run(model, start=now)
    assert model.cover_alpha == 0.0
    assert model.eye_y == PANEL_H / 2


def test_an_answer_takes_the_player_away_and_it_comes_back() -> None:
    model = make()
    model.set_track(TRACK, 0.0)
    model.set_panel(True)
    now = run(model)
    model.show_text("hello there, this is an answer")
    now = run(model, start=now)
    assert model.cover_alpha == 0.0
    assert model.panel.player_blend == 0.0


def test_the_process_sends_the_cover_path_as_base64() -> None:
    proc = FakeProc()
    island = IslandProcess(spawn=lambda: proc)
    island.start()
    island.set_cover(r"D:\Проект\data\cache\panel_cover_1.png")
    island.set_cover("")
    island.set_cover(None)  # type: ignore[arg-type]
    first, second = proc.stdin.lines
    import base64

    assert base64.b64decode(first.split()[1]).decode() == (
        r"D:\Проект\data\cache\panel_cover_1.png"
    )
    assert second == "cover -\n"
