import pytest

from friday.eye_gaze import IDLE_RETURN_SECONDS
from friday.island_model import IslandModel


def _measure(text: str) -> tuple[float, float]:
    return (min(len(text) * 8.0, 300.0), 18.0 if text else 0.0)


def _make_model(eye_seed: int | None = 1) -> IslandModel:
    model = IslandModel(_measure, 18.0, eye_seed=eye_seed)
    model.set_look("eyes")
    return model


def _advance(model: IslandModel, seconds: float, start: float) -> float:
    dt = 0.05
    now = start
    for _ in range(round(seconds / dt)):
        now += dt
        model.tick(dt, now)
    return now


def test_eyes_follow_cursor_in_idle():
    model = _make_model()
    model.set_cursor(1800.0, 500.0, 960.0, 17.0)
    _advance(model, 1.0, 0.0)

    left, right = model.icon_shapes
    assert left[0] + right[0] > 5.0
    assert left[1] > 0.5 and right[1] > 0.5


def test_eyes_return_to_centre_after_five_seconds_still():
    right_gaze = _make_model(eye_seed=1)
    left_gaze = _make_model(eye_seed=1)
    right_gaze.set_cursor(1800.0, 500.0, 960.0, 17.0)
    left_gaze.set_cursor(120.0, 500.0, 960.0, 17.0)
    now = _advance(right_gaze, 1.0, 0.0)
    _advance(left_gaze, 1.0, 0.0)
    r_left, r_right = right_gaze.icon_shapes
    l_left, l_right = left_gaze.icon_shapes
    assert r_left[0] + r_right[0] > 5.0
    assert l_left[0] + l_right[0] < -5.0

    _advance(right_gaze, IDLE_RETURN_SECONDS + 2.0, now)
    _advance(left_gaze, IDLE_RETURN_SECONDS + 2.0, now)
    for a, b in zip(right_gaze.icon_shapes, left_gaze.icon_shapes):
        assert a == pytest.approx(b, abs=1e-4)


@pytest.mark.parametrize(
    "state", ["listening", "thinking", "speaking", "loading", "error"]
)
def test_eyes_do_not_follow_cursor_outside_idle(state):
    gazed = _make_model(eye_seed=1)
    control = _make_model(eye_seed=1)

    gazed.set_cursor(1800.0, 500.0, 960.0, 17.0)
    now = _advance(gazed, 1.0, 0.0)
    _advance(control, 1.0, 0.0)

    gazed.set_state(state)
    control.set_state(state)
    _advance(gazed, 2.0, now)
    _advance(control, 2.0, now)

    for a, b in zip(gazed.icon_shapes, control.icon_shapes):
        assert a == pytest.approx(b, abs=1e-4)


def test_eyes_stop_following_while_text_is_shown_and_resume_after_clear():
    model = _make_model()
    model.set_cursor(1800.0, 500.0, 960.0, 17.0)
    now = _advance(model, 1.0, 0.0)
    assert sum(s[0] for s in model.icon_shapes) > 5.0

    model.show_text("Привет!")
    now = _advance(model, 2.0, now)
    left, right = model.icon_shapes
    assert left[0] == pytest.approx(-right[0])
    assert left[1] == pytest.approx(0.0)

    model.clear_text()
    model.set_cursor(100.0, 500.0, 960.0, 17.0)
    _advance(model, 1.5, now)
    assert sum(s[0] for s in model.icon_shapes) < -5.0


def test_switching_from_another_look_to_eyes_tracks_cursor():
    model = IslandModel(_measure, 18.0)
    model.set_look("dot")
    now = _advance(model, 10.0, 0.0)

    model.set_look("eyes")
    model.set_cursor(1800.0, 500.0, 960.0, 17.0)
    _advance(model, 1.0, now)
    assert sum(s[0] for s in model.icon_shapes) > 5.0


def test_eye_outlines_are_independent_and_reset_on_look_change():
    model = _make_model()
    model.set_cursor(1500, 90, 960, 17)
    _advance(model, 0.4, 0)
    left, right = model.eye_outlines
    assert left and right and model.gaze_offset[0] > 0
    left.clear()
    right.clear()
    assert all(model.eye_outlines)
    model.set_look("dot")
    assert model.eye_outlines == ([], [])
    model.set_look("eyes")
    assert model.gaze_offset == (0.0, 0.0)
    assert all(model.eye_outlines)
