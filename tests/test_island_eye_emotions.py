import pytest

from friday.island_model import IslandModel
from friday.eye_sleep import EyeSleep


def _measure(text: str) -> tuple[float, float]:
    return (min(len(text) * 8.0, 300.0), 18.0 if text else 0.0)


def _advance(model: IslandModel, seconds: float, start: float = 0.0) -> float:
    dt = 0.02
    now = start
    for _ in range(round(seconds / dt)):
        now += dt
        model.tick(dt, now)
    return now


def test_eye_outlines_only_generated_for_eyes_look():
    model = IslandModel(_measure, 18.0, eye_seed=1)
    assert model.eye_outlines == ([], [])
    assert model.active_emotion is None

    model.set_look("eyes")
    left, right = model.eye_outlines
    assert len(left) >= 20 and len(right) >= 20

    model.set_look("blobs")
    assert model.eye_outlines == ([], [])


def test_loading_to_idle_triggers_wake_greet_and_finish_reveal_smiles():
    model = IslandModel(_measure, 18.0, eye_seed=2)
    model.set_look("eyes")
    model.set_state("loading")
    now = _advance(model, 0.8)

    model.set_state("idle")
    assert model.active_emotion == "wake_greet"
    now = _advance(model, 1.3, start=now)

    model.set_state("speaking")
    model.start_reveal("Привет, чем помочь?")
    now = _advance(model, 0.3, start=now)
    model.reveal_chunk(0, 6, 0.5, now)
    now = _advance(model, 0.04, start=now)
    angle_1 = model.icon_angle

    now = _advance(model, 0.6, start=now)
    model.reveal_chunk(7, 19, 0.5, now)
    now = _advance(model, 0.04, start=now)
    angle_2 = model.icon_angle
    assert abs(angle_1 - angle_2) > 1.0

    model.finish_reveal()
    assert model.active_emotion == "speak_done_smile"


def test_thinking_to_speaking_flashes_and_mic_level_brightens_listening():
    model = IslandModel(_measure, 18.0, eye_seed=4)
    model.set_look("eyes")
    model.set_state("thinking")
    now = _advance(model, 0.6)

    base_speak = IslandModel(_measure, 18.0, eye_seed=4)
    base_speak.set_look("eyes")
    base_speak.set_state("speaking")
    _advance(base_speak, 1.0)
    plain_color = base_speak.dot_color

    model.set_state("speaking")
    assert model.active_emotion == "think_eureka"
    _advance(model, 0.2, start=now)
    assert model.dot_color != plain_color

    quiet = IslandModel(_measure, 18.0, eye_seed=5)
    loud = IslandModel(_measure, 18.0, eye_seed=5)
    for m in (quiet, loud):
        m.set_look("eyes")
        m.set_state("listening")
    _advance(quiet, 0.6)
    loud.set_mic_level(1.0)
    _advance(loud, 0.6)
    assert loud.icon_shapes[0][3] > quiet.icon_shapes[0][3]
    assert loud.dot_color != quiet.dot_color


def test_cursor_movement_smoothly_interrupts_idle_animation():
    model = IslandModel(_measure, 18.0, eye_seed=7)
    model.set_look("eyes")
    now = 0.0
    # Initial stationary cursor does not suppress idle animations.
    model.set_cursor(960.0, 17.0, 960.0, 17.0)
    while model.active_emotion is None:
        now += 0.02
        model.tick(0.02, now)

    before = model.icon_shapes
    # Deliberate mouse movement interrupts the idle emotion and smoothly turns toward cursor.
    model.set_cursor(1800.0, 500.0, 960.0, 17.0)
    now += 0.02
    model.tick(0.02, now)
    assert model.active_emotion is None
    step1 = model.icon_shapes
    # First frame after interrupt must not teleport across the island.
    assert abs(step1[0][0] - before[0][0]) < 1.5

    now = _advance(model, 0.7, start=now)
    left, right = model.icon_shapes
    assert (left[0] + right[0]) > 6.0


def test_island_model_falls_asleep_and_wakes_on_cursor_or_state():
    model = IslandModel(
        _measure,
        18.0,
        eye_seed=1,
        eye_sleep=EyeSleep(sleep_after=2.0, drowsy_seconds=1.0),
    )
    model.set_look("eyes")
    model.set_cursor(960.0, 17.0, 960.0, 17.0)
    now = _advance(model, 4.6)
    assert model.eye_sleepiness == pytest.approx(1.0)
    asleep_h = model.icon_shapes[0][3]
    assert asleep_h < 5.0

    # Moving the cursor wakes the sleeping eyes smoothly.
    model.set_cursor(1400.0, 300.0, 960.0, 17.0)
    now = _advance(model, 0.5, start=now)
    assert model.eye_sleepiness == 0.0
    assert model.icon_shapes[0][3] > 7.5
