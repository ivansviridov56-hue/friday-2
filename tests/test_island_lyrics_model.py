"""The island model while a lyric line is shown."""

from __future__ import annotations

from friday.island_lyrics import LYRIC_EYE_SCALE
from friday.island_model import CAP_H, CAP_W, IslandModel

LINE = "x" * 40


def _measure(text: str) -> tuple[float, float]:
    return (len(text) * 7.0, 17.0 if text else 0.0)


def _model(mode: str = "one") -> IslandModel:
    model = IslandModel(_measure, 17.0, eye_seed=1)
    model.set_look("eyes")
    model.set_eye_music("groove")
    model.set_lyric_mode(mode)
    return model


def _advance(model: IslandModel, seconds: float = 2.0) -> None:
    for i in range(round(seconds / 0.02)):
        model.tick(0.02, i * 0.02)


def _span(model: IslandModel) -> float:
    left, right = model.eye_outlines
    xs = [x for x, _ in left + right]
    return max(xs) - min(xs)


def test_a_line_widens_the_island_and_shrinks_the_eyes() -> None:
    model = _model()
    _advance(model)
    wide_eyes = _span(model)
    model.set_lyrics(0, LINE, "")
    _advance(model)
    assert model.body_w > CAP_W
    assert model.icon_scale == LYRIC_EYE_SCALE
    assert _span(model) < wide_eyes


def test_no_cursor_gaze_but_still_dancing() -> None:
    model = _model()
    model.set_lyrics(0, LINE, "")
    _advance(model)
    assert not model._gaze_active()
    assert model._groove_active()


def test_two_lines_make_the_island_taller() -> None:
    model = _model("two")
    model.set_lyrics(0, LINE, LINE)
    _advance(model)
    assert model.body_h > CAP_H


def test_listening_hides_the_line_and_idle_brings_it_back() -> None:
    model = _model()
    model.set_lyrics(0, LINE, "")
    _advance(model)
    model.set_state("listening")
    _advance(model)
    assert model.body_w == CAP_W
    assert model.lyrics.text_alpha == 0.0
    model.set_state("idle")
    _advance(model)
    assert model.body_w > CAP_W


def test_answer_text_wins_over_the_line() -> None:
    model = _model()
    model.set_lyrics(0, LINE, "")
    _advance(model)
    model.show_text("answer")
    _advance(model)
    assert model.lyrics.blend == 0.0


def test_other_looks_keep_their_size() -> None:
    model = _model()
    model.set_look("dot")
    model.set_lyrics(0, LINE, "")
    _advance(model)
    assert model.icon_scale == 1.0


def test_without_a_mode_nothing_changes() -> None:
    model = IslandModel(_measure, 17.0)
    model.set_lyrics(0, LINE, "")
    _advance(model)
    assert model.body_w == CAP_W
