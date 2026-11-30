import pytest

from friday.eye_groove import GroovePose
from friday.island_looks import (
    BARS,
    BAR_MAX,
    BAR_MIN,
    BAR_STEP,
    BLINK_PERIOD,
    BLINK_SECONDS,
    DEFAULT_LOOK,
    LOOKS,
    blend_shapes,
    look_or_default,
    look_shapes,
)

STATES = ["idle", "listening", "thinking", "speaking", "loading", "error"]


def times():
    return [i * 0.137 for i in range(200)]


def test_the_known_looks():
    assert set(LOOKS) == {"dot", "eyes", "equalizer", "blobs"}
    assert DEFAULT_LOOK == "dot"


def test_look_or_default():
    assert look_or_default("eyes") == "eyes"
    assert look_or_default("nope") == DEFAULT_LOOK
    assert look_or_default("") == DEFAULT_LOOK
    assert look_or_default(None) == DEFAULT_LOOK


def test_an_unknown_look_raises():
    with pytest.raises(ValueError):
        look_shapes("nope", "idle", 0.0)


# ---- dot ----
def test_dot_is_one_centred_circle():
    ((cx, cy, w, h, r),) = look_shapes("dot", "idle", 0.0)
    assert (cx, cy) == (0.0, 0.0)
    assert w == h == 2 * r


def test_dot_grows_with_the_pulse():
    small = look_shapes("dot", "speaking", 0.0, 0.0)[0][2]
    big = look_shapes("dot", "speaking", 0.0, 1.0)[0][2]
    assert big > small


def test_dot_pulse_is_clamped():
    assert look_shapes("dot", "idle", 0.0, 5.0) == look_shapes("dot", "idle", 0.0, 1.0)


# ---- eyes ----
def test_two_eyes_mirror_each_other():
    left, right = look_shapes("eyes", "idle", 2.0)
    assert left[0] == pytest.approx(-right[0])
    assert left[1:] == right[1:]


def test_eyes_are_open_between_blinks():
    open_h = look_shapes("eyes", "idle", BLINK_PERIOD / 2)[0][3]
    assert open_h == pytest.approx(9.0)


def test_eyes_close_when_blinking():
    open_h = look_shapes("eyes", "idle", BLINK_PERIOD / 2)[0][3]
    closed_h = look_shapes("eyes", "idle", BLINK_SECONDS / 2)[0][3]
    assert closed_h < 0.3 * open_h


def test_a_blink_repeats_every_period():
    a = look_shapes("eyes", "idle", BLINK_SECONDS / 2)
    b = look_shapes("eyes", "idle", BLINK_SECONDS / 2 + BLINK_PERIOD)
    assert a == b


def test_listening_eyes_are_wider_open_and_never_blink():
    heights = {look_shapes("eyes", "listening", t)[0][3] for t in times()}
    assert len(heights) == 1
    assert heights.pop() > look_shapes("eyes", "idle", BLINK_PERIOD / 2)[0][3]


def test_thinking_eyes_look_up_and_sway():
    ys = {round(s[1], 6) for t in times() for s in look_shapes("eyes", "thinking", t)}
    xs = {round(look_shapes("eyes", "thinking", t)[0][0], 3) for t in times()}
    assert ys == {-2.0}
    assert len(xs) > 5


def test_speaking_eyes_grow_with_the_pulse():
    t = BLINK_PERIOD / 2
    small = look_shapes("eyes", "speaking", t, 0.0)[0][3]
    big = look_shapes("eyes", "speaking", t, 1.0)[0][3]
    assert big > small


def test_eyes_shift_toward_cursor_gaze():
    t = BLINK_PERIOD / 2
    neutral = look_shapes("eyes", "idle", t)
    right = look_shapes("eyes", "idle", t, gaze=(0.8, 0.0))
    left = look_shapes("eyes", "idle", t, gaze=(-0.8, 0.0))
    down = look_shapes("eyes", "idle", t, gaze=(0.0, 0.8))
    up = look_shapes("eyes", "idle", t, gaze=(0.0, -0.8))

    assert right[0][0] > neutral[0][0] and right[1][0] > neutral[1][0]
    assert left[0][0] < neutral[0][0] and left[1][0] < neutral[1][0]
    assert down[0][1] > 0.0 and down[1][1] > 0.0
    assert up[0][1] < 0.0 and up[1][1] < 0.0


def test_eyes_gaze_adds_perspective_and_narrows_gap():
    t = BLINK_PERIOD / 2
    neutral_l, neutral_r = look_shapes("eyes", "idle", t)
    right_l, right_r = look_shapes("eyes", "idle", t, gaze=(1.0, 0.0))
    left_l, left_r = look_shapes("eyes", "idle", t, gaze=(-1.0, 0.0))

    assert right_r[3] > right_l[3]
    assert left_l[3] > left_r[3]
    assert (right_r[0] - right_l[0]) < (neutral_r[0] - neutral_l[0])


def test_eyes_gaze_is_clamped_and_stays_drawable():
    t = BLINK_PERIOD / 2
    assert look_shapes("eyes", "idle", t, gaze=(5.0, -5.0)) == look_shapes(
        "eyes", "idle", t, gaze=(1.0, -1.0)
    )
    for gx, gy in [(-1.0, -1.0), (1.0, 1.0), (-1.0, 1.0), (1.0, -1.0)]:
        for _, _, w, h, r in look_shapes("eyes", "idle", t, gaze=(gx, gy)):
            assert w > 0 and h > 0
            assert 0 <= r <= min(w, h) / 2 + 1e-9


@pytest.mark.parametrize("look", ["dot", "equalizer", "blobs"])
def test_other_looks_ignore_gaze(look):
    assert look_shapes(look, "idle", 1.0, 0.5, gaze=(0.8, -0.5)) == look_shapes(
        look, "idle", 1.0, 0.5
    )


def test_eyes_shift_and_tilt_with_groove():
    t = BLINK_PERIOD / 2
    neutral = look_shapes("eyes", "idle", t)
    swayed = look_shapes(
        "eyes", "idle", t, groove=GroovePose(dx=2.0, dy=1.2, angle=7.0)
    )
    assert swayed[0][0] > neutral[0][0] and swayed[1][0] > neutral[1][0]
    assert swayed[0][1] < swayed[1][1]
    assert (swayed[0][1] + swayed[1][1]) / 2 == pytest.approx(1.2)

    tilted_left = look_shapes(
        "eyes", "idle", t, groove=GroovePose(dx=-2.0, dy=0.5, angle=-7.0)
    )
    assert tilted_left[0][1] > tilted_left[1][1]


def test_eyes_scale_supports_asymmetric_left_right_shapes():
    t = BLINK_PERIOD / 2
    neutral_l, neutral_r = look_shapes("eyes", "idle", t)
    scaled_l, scaled_r = look_shapes(
        "eyes",
        "idle",
        t,
        groove=GroovePose(w_mul_l=1.2, h_mul_l=0.75, w_mul_r=1.05, h_mul_r=1.1),
    )
    assert scaled_l[2] > neutral_l[2]
    assert scaled_l[3] < neutral_l[3]
    assert scaled_r[3] > neutral_r[3]
    for _, _, w, h, r in (scaled_l, scaled_r):
        assert 0 <= r <= min(w, h) / 2 + 1e-9


def test_eyes_groove_combines_with_gaze():
    t = BLINK_PERIOD / 2
    gaze_only = look_shapes("eyes", "idle", t, gaze=(0.8, 0.2))
    combined = look_shapes(
        "eyes",
        "idle",
        t,
        gaze=(0.8, 0.2),
        groove=GroovePose(dx=1.5, dy=1.0, angle=6.0, w_mul_l=1.1, w_mul_r=1.1),
    )
    assert combined[0][0] > gaze_only[0][0]
    assert combined[1][1] > gaze_only[1][1]
    for _, _, w, h, r in combined:
        assert w > 0 and h > 0
        assert 0 <= r <= min(w, h) / 2 + 1e-9


@pytest.mark.parametrize("look", ["dot", "equalizer", "blobs"])
def test_other_looks_ignore_groove(look):
    groove = GroovePose(dx=2.0, dy=1.5, angle=7.0, w_mul_l=1.3, h_mul_l=0.8)
    assert look_shapes(look, "idle", 1.0, 0.5, groove=groove) == look_shapes(
        look, "idle", 1.0, 0.5
    )


def test_blend_shapes_endpoints_midpoint_and_mismatch():
    a = [(-5.0, 0.0, 5.0, 9.0, 2.5), (5.0, 0.0, 5.0, 9.0, 2.5)]
    b = [(-5.0, -2.0, 5.0, 3.0, 1.5), (5.0, -2.0, 5.0, 3.0, 1.5)]
    assert blend_shapes(a, b, 0.0) == a
    assert blend_shapes(a, b, -0.5) == a
    assert blend_shapes(a, b, 1.0) == b
    assert blend_shapes(a, b, 1.5) == b
    assert blend_shapes(a, b, 0.5) == [
        (-5.0, -1.0, 5.0, 6.0, 2.0),
        (5.0, -1.0, 5.0, 6.0, 2.0),
    ]
    assert blend_shapes(a[:1], b, 0.5) == b


# ---- equalizer ----
def test_equalizer_has_evenly_spaced_centred_bars():
    bars = look_shapes("equalizer", "speaking", 1.0)
    assert len(bars) == BARS
    xs = [b[0] for b in bars]
    assert sum(xs) == pytest.approx(0.0)
    assert [round(b - a, 6) for a, b in zip(xs, xs[1:])] == [BAR_STEP] * (BARS - 1)


@pytest.mark.parametrize("state", STATES)
def test_bar_heights_stay_in_range(state):
    for t in times():
        for _, _, _, h, _ in look_shapes("equalizer", state, t):
            assert BAR_MIN - 1e-9 <= h <= BAR_MAX + 1e-9


def _average(state):
    values = [b[3] for t in times() for b in look_shapes("equalizer", state, t)]
    return sum(values) / len(values)


def test_speaking_moves_more_than_idle():
    assert _average("speaking") > _average("idle")
    assert _average("listening") > _average("idle")


def test_the_bars_move_with_time():
    a = look_shapes("equalizer", "listening", 1.0)
    b = look_shapes("equalizer", "listening", 1.3)
    assert a != b


# ---- all looks ----
@pytest.mark.parametrize("look", LOOKS)
@pytest.mark.parametrize("state", STATES + ["something-new"])
def test_every_shape_is_drawable(look, state):
    for t in times():
        for cx, cy, w, h, r in look_shapes(look, state, t, 0.5):
            assert w > 0 and h > 0
            assert 0 <= r <= min(w, h) / 2 + 1e-9
