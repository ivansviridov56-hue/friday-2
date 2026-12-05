"""The panel inside the island model: size, answers, lyrics and cursor gaze."""

from __future__ import annotations

from friday.island_model import CAP_H, CAP_W, IslandModel
from friday.island_panel import PANEL_H, PANEL_W


def make(look: str = "eyes") -> IslandModel:
    model = IslandModel(lambda text: (len(text) * 7.0, 16.0), 16.0, eye_seed=1)
    model.set_look(look)
    return model


def run(model: IslandModel, seconds: float = 2.0, start: float = 0.0) -> float:
    now = start
    for _ in range(int(seconds / 0.02)):
        now += 0.02
        model.tick(0.02, now)
    return now


def test_the_panel_opens_to_its_size_and_closes_back() -> None:
    model = make()
    model.set_panel(True)
    now = run(model)
    assert (model.body_w, model.body_h) == (PANEL_W, PANEL_H)
    model.set_panel(False)
    run(model, start=now)
    assert (model.body_w, model.body_h) == (CAP_W, CAP_H)


def test_eyes_keep_their_size_in_the_panel() -> None:
    model = make()
    model.set_panel(True)
    run(model)
    assert model.icon_scale == 1.0


def test_an_answer_is_shown_the_old_way_and_then_the_panel_returns() -> None:
    plain = make()
    plain.show_text("hello there, this is an answer")
    run(plain)
    model = make()
    model.set_panel(True)
    now = run(model)
    model.show_text("hello there, this is an answer")
    now = run(model, start=now)
    assert (model.body_w, model.body_h) == (plain.body_w, plain.body_h)
    assert model.panel.blend == 0.0
    model.clear_text()
    run(model, start=now)
    assert (model.body_w, model.body_h) == (PANEL_W, PANEL_H)


def test_the_panel_stays_while_she_listens() -> None:
    model = make()
    model.set_panel(True)
    now = run(model)
    model.set_state("listening")
    run(model, start=now)
    assert model.body_h == PANEL_H


def test_lyrics_are_hidden_while_the_panel_is_open() -> None:
    model = make()
    model.set_lyric_mode("one")
    model.set_lyrics(0, "a line of a song", "")
    now = run(model)
    assert model.lyrics.blend == 1.0
    model.set_panel(True)
    now = run(model, start=now)
    assert model.lyrics.blend == 0.0
    assert (model.body_w, model.body_h) == (PANEL_W, PANEL_H)
    model.set_panel(False)
    run(model, start=now)
    assert model.lyrics.blend == 1.0


def test_gaze_starts_from_the_eyes_in_the_middle_of_the_panel() -> None:
    model = make()
    model.set_panel(True)
    now = run(model)
    # a cursor level with the lowered eyes, far to the right: no up or down look
    for i in range(40):
        model.set_cursor(900.0 + (i % 2) * 3, PANEL_H / 2, 500.0, CAP_H / 2)
        now += 0.02
        model.tick(0.02, now)
    gx, gy = model.gaze_offset
    assert gx > 0.8
    assert abs(gy) < 0.05


def test_eyes_do_not_dip_while_the_panel_closes() -> None:
    from friday.island_track import TrackInfo

    model = make()
    model.set_track(TrackInfo("title", "artist", True, 0.0, 200.0), 0.0)
    model.set_panel(True)
    now = run(model, 1.0)
    top = model.eye_y
    model.set_panel(False)
    for _ in range(40):
        now += 0.02
        model.tick(0.02, now)
        assert model.eye_y <= top + 0.01  # never lower than the top strip
    assert model.eye_y == CAP_H / 2


def test_eyes_still_slide_to_the_middle_when_the_track_goes_while_open() -> None:
    from friday.island_track import NO_TRACK, TrackInfo

    model = make()
    model.set_track(TrackInfo("title", "artist", True, 0.0, 200.0), 0.0)
    model.set_panel(True)
    now = run(model, 1.0)
    model.set_track(NO_TRACK, now)
    run(model, 1.0, start=now)
    assert abs(model.eye_y - PANEL_H / 2) < 0.01
