import pytest

from friday.eye_emotions import EyeEmotionEngine, compose_eye_expression
from friday.eye_geometry import EyeExpression
from friday.eye_groove import GroovePose
from friday.eye_sleep import EyeSleep


def _run(
    engine: EyeEmotionEngine,
    seconds: float,
    start: float = 0.0,
    dt: float = 0.02,
    **tick_kw,
) -> float:
    now = start
    for _ in range(round(seconds / dt)):
        now += dt
        engine.tick(dt, now, **tick_kw)
    return now


def test_idle_triggers_varied_non_repeating_emotions():
    engine = EyeEmotionEngine(seed=7)
    seen: list[str] = []
    now = 0.0
    for _ in range(2000):  # 40 s
        now += 0.02
        engine.tick(0.02, now)
        name = engine.active_emotion
        if name is not None and (not seen or seen[-1] != name):
            seen.append(name)

    assert len(set(seen)) >= 4
    for a, b in zip(seen, seen[1:]):
        assert a != b


def test_gaze_music_and_expanded_suppress_new_idle_emotions():
    for flag in ({"gaze_active": True}, {"music_active": True}, {"expanded": True}):
        engine = EyeEmotionEngine(seed=3)
        now = 0.0
        for _ in range(600):
            now += 0.02
            engine.tick(0.02, now, **flag)
            assert engine.active_emotion is None


def test_non_idle_states_rotate_across_cycles_and_activations():
    for state in ("thinking", "speaking", "listening", "loading", "error"):
        engine = EyeEmotionEngine(seed=11)
        engine.set_state(state)
        observed: set[str] = set()
        now = 0.0
        for _ in range(500):  # 10 s
            now += 0.02
            engine.tick(0.02, now)
            if engine.active_emotion is not None:
                observed.add(engine.active_emotion)
        assert len(observed) >= 2, f"expected multiple animations in {state!r}"


def test_loading_to_idle_triggers_wake_greet_smile():
    engine = EyeEmotionEngine(seed=1)
    engine.set_state("loading")
    now = _run(engine, 1.0)
    engine.set_state("idle")
    assert engine.active_emotion == "wake_greet"

    arches: list[float] = []
    for _ in range(55):
        now += 0.02
        engine.tick(0.02, now)
        arches.append(engine.expression.left.bottom_arch)
    assert max(arches) > 0.7


def test_thinking_to_speaking_triggers_eureka_then_speaking_stance():
    engine = EyeEmotionEngine(seed=5)
    engine.set_state("thinking")
    now = _run(engine, 0.8)
    engine.set_state("speaking")
    assert engine.active_emotion == "think_eureka"

    flashes: list[float] = []
    for _ in range(30):
        now += 0.02
        engine.tick(0.02, now)
        flashes.append(engine.expression.flash)
    assert max(flashes) > 0.2

    now = _run(engine, 0.5, start=now)
    assert engine.active_emotion is not None
    assert engine.active_emotion.startswith("speak_")


def test_error_transition_shakes_before_resting_error_pose():
    engine = EyeEmotionEngine(seed=2)
    engine.set_state("error")
    assert engine.active_emotion == "error_wince"
    xs: list[float] = []
    now = 0.0
    for _ in range(50):
        now += 0.02
        engine.tick(0.02, now)
        xs.append(engine.expression.dx)
    assert max(xs) > 1.5 and min(xs) < -1.5

    now = _run(engine, 0.8, start=now)
    assert engine.active_emotion is not None
    assert engine.active_emotion.startswith("error_")


def test_speaking_done_event_triggers_contented_smile():
    engine = EyeEmotionEngine(seed=4)
    engine.set_state("speaking")
    now = _run(engine, 0.5)
    engine.trigger_event("speaking_done")
    assert engine.active_emotion == "speak_done_smile"
    now = _run(engine, 0.3, start=now)
    assert engine.expression.left.bottom_arch > 0.6


def test_speech_chunk_gives_alternating_tilt_and_decays():
    engine = EyeEmotionEngine(seed=9)
    engine.set_state("speaking")
    now = _run(engine, 0.4)
    base_angle = engine.expression.head_angle
    engine.on_speech_chunk(0.5)
    now = _run(engine, 0.02, start=now)
    angle_1 = engine.expression.head_angle - base_angle

    now = _run(engine, 0.8, start=now)
    base_angle_2 = engine.expression.head_angle
    engine.on_speech_chunk(0.5)
    now = _run(engine, 0.02, start=now)
    angle_2 = engine.expression.head_angle - base_angle_2

    assert abs(angle_1) > 1.5
    assert angle_1 * angle_2 < 0.0


def test_mic_level_widens_and_brightens_listening_eyes():
    quiet = EyeEmotionEngine(seed=6)
    loud = EyeEmotionEngine(seed=6)
    quiet.set_state("listening")
    loud.set_state("listening")
    _run(quiet, 0.6)
    loud.set_mic_level(0.95)
    _run(loud, 0.6)

    assert loud.expression.left.h_mul > quiet.expression.left.h_mul + 0.05
    assert loud.expression.left.w_mul > quiet.expression.left.w_mul + 0.04
    assert loud.expression.flash > quiet.expression.flash + 0.1

    loud.set_state("idle")
    _run(loud, 0.8)
    assert loud.expression.flash < 0.05 or loud.active_emotion is not None


def test_organic_blinking_in_idle_and_suppressed_in_error():
    idle_eng = EyeEmotionEngine(seed=10)
    min_h = 1.0
    now = 0.0
    for _ in range(500):  # 10 s
        now += 0.02
        idle_eng.tick(0.02, now, gaze_active=True)
        min_h = min(min_h, idle_eng.expression.left.h_mul)
    assert min_h < 0.35

    err_eng = EyeEmotionEngine(seed=10)
    err_eng.set_state("error")
    now = _run(err_eng, 1.2)
    heights = []
    for _ in range(400):
        now += 0.02
        err_eng.tick(0.02, now)
        heights.append(err_eng.expression.left.h_mul)
    assert min(heights) > 0.5


def test_compose_eye_expression_combines_layers_cleanly():
    base = EyeExpression(dx=1.0, dy=-1.0, head_angle=3.0, flash=0.1)
    groove = GroovePose(dx=2.0, dy=0.5, angle=5.0, w_mul_l=1.1, h_mul_r=0.9, flash=0.4)
    composed = compose_eye_expression(
        base,
        "speaking",
        pulse=1.0,
        gaze=(1.0, 0.0),
        groove=groove,
        allow_gaze=0.5,
    )
    assert composed.dx == pytest.approx(1.0 + 5.0 + 2.0)
    assert composed.head_angle == pytest.approx(8.0)
    assert composed.left.h_mul < composed.right.h_mul * 1.15
    assert composed.flash == pytest.approx(0.4)


def test_allow_gaze_ramps_smoothly_when_idle_reaction_ends():
    engine = EyeEmotionEngine(seed=7)
    now = 0.0
    # Wait until an idle reaction with allow_gaze=0.0 starts.
    while engine.active_emotion is None or engine.allow_gaze > 0.2:
        now += 0.02
        engine.tick(0.02, now)

    engine.interrupt_idle()
    assert engine.active_emotion is None
    # Right after interrupting, allow_gaze ramps smoothly instead of jumping to 1.0 in 1 frame.
    assert engine.allow_gaze < 0.35
    now = _run(engine, 0.04, start=now)
    assert 0.15 < engine.allow_gaze < 0.75
    _run(engine, 0.8, start=now)
    assert engine.allow_gaze == pytest.approx(1.0)


def test_idle_sleeps_after_quiet_time_and_wakes_smoothly():
    engine = EyeEmotionEngine(
        seed=7, sleep=EyeSleep(sleep_after=2.0, drowsy_seconds=1.0)
    )
    now = _run(engine, 4.6)
    assert engine.sleepiness == pytest.approx(1.0)
    assert engine.active_emotion is None
    assert engine.expression.left.top_lid > 0.8

    engine.interrupt_idle()
    now = _run(engine, 0.5, start=now)
    assert engine.sleepiness == 0.0
    assert engine.expression.left.top_lid < 0.1
