import pytest

from friday.eye_catalog import (
    EMOTIONS,
    EVENT_REACTIONS,
    STATE_POOLS,
    TRANSITIONS,
    EmotionDef,
    register_emotion,
    sample_emotion,
)
from friday.eye_geometry import EyeExpression, EyeSide, eye_outlines

ALL_STATES = ("idle", "listening", "thinking", "speaking", "loading", "error")


def test_every_state_has_multiple_emotions():
    for state in ALL_STATES:
        pool = STATE_POOLS.get(state, ())
        assert len(pool) >= 2, f"state {state!r} should have multiple emotions"


def test_all_pool_transition_and_event_references_exist():
    for state, pool in STATE_POOLS.items():
        assert len(pool) > 0
        for slot in pool:
            assert slot.name in EMOTIONS, f"missing {slot.name!r} for {state!r}"
            assert slot.weight > 0.0
    for pair, name in TRANSITIONS.items():
        assert name in EMOTIONS, f"missing transition {name!r} for {pair!r}"
    for event, name in EVENT_REACTIONS.items():
        assert name in EMOTIONS, f"missing event reaction {name!r} for {event!r}"


def test_every_emotion_samples_to_valid_geometry_across_cycle():
    for emotion in EMOTIONS.values():
        for step in range(11):
            u = step / 10.0
            expr = sample_emotion(emotion, u)
            left, right = eye_outlines(expr, 5.0, 9.0, 5.5)
            assert len(left) >= 20 and len(right) >= 20


def test_looping_emotion_wraps_and_one_shot_clamps():
    looping = EMOTIONS["think_recall"]
    assert looping.loop is True
    assert sample_emotion(looping, 0.25) == sample_emotion(looping, 1.25)

    one_shot = EMOTIONS["idle_happy"]
    assert one_shot.loop is False
    assert sample_emotion(one_shot, -0.5) == sample_emotion(one_shot, 0.0)
    assert sample_emotion(one_shot, 2.5) == sample_emotion(one_shot, 1.0)


def test_snap_ease_moves_faster_in_mid_transition_than_smooth():
    snap = EmotionDef(
        "tmp_snap",
        1.0,
        False,
        ((0.0, EyeExpression()), (1.0, EyeExpression(dx=10.0))),
        ease="snap",
    )
    smooth = EmotionDef(
        "tmp_smooth",
        1.0,
        False,
        ((0.0, EyeExpression()), (1.0, EyeExpression(dx=10.0))),
        ease="smooth",
    )
    # Near u=0.8, double-smoothstep approaches the target closer than single smoothstep.
    assert sample_emotion(snap, 0.8).dx > sample_emotion(smooth, 0.8).dx


def test_register_emotion_validates_and_adds_to_pool():
    backup_emotions = dict(EMOTIONS)
    backup_pools = dict(STATE_POOLS)
    try:
        custom = EmotionDef(
            "custom_test",
            1.5,
            False,
            (
                (0.0, EyeExpression()),
                (0.5, EyeExpression(left=EyeSide(bottom_arch=0.9))),
                (1.0, EyeExpression()),
            ),
        )
        register_emotion(custom, state="idle", weight=2.0)
        assert "custom_test" in EMOTIONS
        assert any(
            s.name == "custom_test" and s.weight == 2.0 for s in STATE_POOLS["idle"]
        )

        with pytest.raises(ValueError):
            register_emotion(EmotionDef("bad_dur", 0.0, False, custom.frames))
        with pytest.raises(ValueError):
            register_emotion(
                EmotionDef(
                    "bad_span",
                    1.0,
                    False,
                    ((0.1, EyeExpression()), (1.0, EyeExpression())),
                )
            )
        with pytest.raises(ValueError):
            register_emotion(
                EmotionDef("bad_ease", 1.0, False, custom.frames, ease="linear")
            )
    finally:
        EMOTIONS.clear()
        EMOTIONS.update(backup_emotions)
        STATE_POOLS.clear()
        STATE_POOLS.update(backup_pools)
