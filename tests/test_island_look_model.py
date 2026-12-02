import pytest

from friday.island_looks import ICON_BLEND_SECONDS, look_shapes
from friday.island_model import IslandModel


def fake_measure(text: str) -> tuple[float, float]:
    return (len(text) * 7.0, 17.0)


def make() -> IslandModel:
    return IslandModel(fake_measure, 17.0)


def test_the_default_look_is_the_dot():
    m = make()
    assert m.look == "dot"
    assert len(m.icon_shapes) == 1


def test_set_look_changes_the_shapes():
    m = make()
    m.set_look("eyes")
    assert m.look == "eyes"
    assert len(m.icon_shapes) == 2
    m.set_look("equalizer")
    assert len(m.icon_shapes) == 4


def test_an_unknown_look_falls_back_to_the_dot():
    m = make()
    m.set_look("eyes")
    m.set_look("nope")
    assert m.look == "dot"


def test_the_icon_time_moves_with_ticks():
    m = make()
    m.set_look("equalizer")
    m.set_state("listening")
    before = m.icon_shapes
    m.tick(0.05, 0.05)
    assert m.icon_shapes != before


def test_the_icon_gets_the_state_time_and_pulse():
    m = make()
    m.set_state("speaking")
    m.tick(0.1, 0.1)
    assert m.pulse > 0
    assert m.icon_shapes == look_shapes("dot", "speaking", 0.1, m.pulse)


def test_a_long_pause_between_ticks_is_clamped():
    m = make()
    m.tick(5.0, 5.0)
    assert m.icon_shapes == look_shapes("dot", "idle", 0.1, 0.0)


def test_the_look_survives_a_state_change():
    m = make()
    m.set_look("eyes")
    m.set_state("thinking")
    assert m.look == "eyes"


def _step(model: IslandModel, count: int, dt: float = 0.1) -> float:
    now = 0.0
    for _ in range(count):
        now += dt
        model.tick(dt, now)
    return now


def test_eyes_blend_smoothly_between_states():
    m = make()
    m.set_look("eyes")
    now = _step(m, 5)  # 0.5 s, open idle eyes

    m.set_state("thinking")
    assert m.icon_shapes[0][3] == pytest.approx(9.0)
    assert m.icon_shapes[0][1] == pytest.approx(0.0)

    now += 0.1
    m.tick(0.1, now)
    assert m.icon_shapes[0][3] < 9.0
    assert m.icon_shapes[0][1] < 0.0

    now = _step(m, 4, now)
    assert m.active_emotion is not None
    assert m.active_emotion.startswith("think_")
    left_poly, right_poly = m.eye_outlines
    assert len(left_poly) >= 20 and len(right_poly) >= 20


def test_rapid_state_switch_continues_from_current_pose():
    m = make()
    m.set_look("eyes")
    now = _step(m, 5)

    m.set_state("error")
    now += 0.1
    m.tick(0.1, now)
    mid = m.icon_shapes
    assert mid[0][3] < 9.0

    m.set_state("listening")
    for a, b in zip(m.icon_shapes, mid):
        assert a == pytest.approx(b, abs=1e-4)

    for _ in range(4):
        now += 0.1
        m.tick(0.1, now)
    assert m.icon_shapes[0][3] > 9.5
    assert m.active_emotion is not None
    assert m.active_emotion.startswith("listen_")
