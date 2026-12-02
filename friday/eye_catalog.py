"""Declarative emotion catalog and keyframe sampler for the island eyes: no Qt."""

from __future__ import annotations

from typing import Any, NamedTuple

from friday.eye_geometry import (
    EyeExpression,
    EyeSide,
    blend_eye_expression,
)
from friday.island_logic import smoothstep

KeyFrame = tuple[float, EyeExpression]


class EmotionDef(NamedTuple):
    """A timed keyframe sequence defining an eye expression or reaction."""

    name: str
    duration: float
    loop: bool
    frames: tuple[KeyFrame, ...]
    allow_gaze: float = 1.0
    allow_blink: bool = True
    ease: str = "smooth"  # "smooth" or "snap"


class EmotionSlot(NamedTuple):
    """Weighted candidate inside a state's emotion pool."""

    name: str
    weight: float = 1.0


def _same(**kw: Any) -> tuple[EyeSide, EyeSide]:
    side = EyeSide(**kw)
    return side, side


def _mir(**kw: Any) -> tuple[EyeSide, EyeSide]:
    left = EyeSide(**kw)
    right = left._replace(
        dx=-left.dx,
        tilt=-left.tilt,
        top_slant=-left.top_slant,
    )
    return left, right


def _pair(
    left: dict[str, Any] | None = None,
    right: dict[str, Any] | None = None,
) -> tuple[EyeSide, EyeSide]:
    return EyeSide(**(left or {})), EyeSide(**(right or {}))


def _e(
    sides: tuple[EyeSide, EyeSide] | None = None,
    **kw: Any,
) -> EyeExpression:
    left, right = sides if sides is not None else (EyeSide(), EyeSide())
    return EyeExpression(left=left, right=right, **kw)


def _snap_curve(k: float) -> float:
    return smoothstep(smoothstep(k))


def sample_emotion(emotion: EmotionDef, progress: float) -> EyeExpression:
    """Evaluate `emotion` at normalized progress (0..1; wraps if looping)."""
    if emotion.loop:
        u = progress % 1.0
    else:
        u = min(max(progress, 0.0), 1.0)
    frames = emotion.frames
    if u <= frames[0][0]:
        return frames[0][1]
    if u >= frames[-1][0]:
        return frames[-1][1]
    for idx in range(len(frames) - 1):
        t0, e0 = frames[idx]
        t1, e1 = frames[idx + 1]
        if u <= t1:
            span = t1 - t0
            if span <= 1e-6:
                return e1
            raw_k = (u - t0) / span
            k = _snap_curve(raw_k) if emotion.ease == "snap" else smoothstep(raw_k)
            return blend_eye_expression(e0, e1, k)
    return frames[-1][1]


def _validate_emotion(emotion: EmotionDef) -> None:
    if emotion.duration <= 0.0:
        raise ValueError(f"emotion {emotion.name!r} duration must be positive")
    if emotion.ease not in ("smooth", "snap"):
        raise ValueError(f"unknown ease mode {emotion.ease!r} in {emotion.name!r}")
    if len(emotion.frames) < 2:
        raise ValueError(f"emotion {emotion.name!r} needs at least 2 keyframes")
    if emotion.frames[0][0] != 0.0 or emotion.frames[-1][0] != 1.0:
        raise ValueError(f"emotion {emotion.name!r} frames must span 0.0..1.0")
    prev = -1.0
    for t, _ in emotion.frames:
        if t < prev:
            raise ValueError(f"emotion {emotion.name!r} keyframes must be sorted")
        prev = t


_N = EyeExpression()
_THINK = _e(_same(h_mul=0.92), dy=-1.8)
_LISTEN = _e(_same(h_mul=1.22, w_mul=1.04))
_SPEAK = _e(_same(h_mul=1.0))
_LOAD = _e(_same(h_mul=0.90))
_SAD = _e(_mir(h_mul=0.88, top_lid=0.36, top_slant=-18.0), dy=1.4)
_GRUMPY = _e(_mir(h_mul=0.88, top_lid=0.44, top_slant=18.0, bottom_lid=0.16), dy=0.5)
_DIZZY = _e(
    _pair(
        {"h_mul": 0.62, "tilt": 14.0, "top_lid": 0.25}, {"h_mul": 1.05, "tilt": -10.0}
    ),
    dy=0.4,
)

EMOTIONS: dict[str, EmotionDef] = {}
STATE_POOLS: dict[str, tuple[EmotionSlot, ...]] = {}

TRANSITIONS: dict[tuple[str, str], str] = {
    ("loading", "idle"): "wake_greet",
    ("idle", "listening"): "listen_perk",
    ("thinking", "speaking"): "think_eureka",
    ("*", "error"): "error_wince",
}

EVENT_REACTIONS: dict[str, str] = {
    "wake": "wake_alert",
    "speaking_done": "speak_done_smile",
}


def register_emotion(
    emotion: EmotionDef,
    state: str | None = None,
    weight: float = 1.0,
) -> None:
    """Validate and register an emotion, optionally adding it to a state's pool."""
    _validate_emotion(emotion)
    EMOTIONS[emotion.name] = emotion
    if state is not None:
        if weight <= 0.0:
            raise ValueError(f"pool weight must be positive for {emotion.name!r}")
        pool = STATE_POOLS.get(state, ())
        filtered = tuple(s for s in pool if s.name != emotion.name)
        STATE_POOLS[state] = filtered + (EmotionSlot(emotion.name, weight),)


def _register_all() -> None:
    # ---- IDLE (one-shot reactions while calm) ----
    _gl_l = _e(
        _pair({"h_mul": 1.08}, {"h_mul": 0.94}), dx=-5.5, dy=-0.6, head_angle=-5.0
    )
    _gl_r = _e(_pair({"h_mul": 0.94}, {"h_mul": 1.08}), dx=5.5, dy=-0.6, head_angle=5.0)
    register_emotion(
        EmotionDef(
            "idle_glance_left",
            2.3,
            False,
            ((0.0, _N), (0.18, _gl_l), (0.78, _gl_l), (1.0, _N)),
            allow_gaze=0.0,
            ease="snap",
        ),
        "idle",
        1.3,
    )
    register_emotion(
        EmotionDef(
            "idle_glance_right",
            2.3,
            False,
            ((0.0, _N), (0.18, _gl_r), (0.78, _gl_r), (1.0, _N)),
            allow_gaze=0.0,
            ease="snap",
        ),
        "idle",
        1.3,
    )
    register_emotion(
        EmotionDef(
            "idle_look_around",
            3.4,
            False,
            (
                (0.0, _N),
                (0.14, _gl_l),
                (0.42, _gl_l),
                (0.58, _gl_r),
                (0.84, _gl_r),
                (1.0, _N),
            ),
            allow_gaze=0.0,
            ease="snap",
        ),
        "idle",
        1.0,
    )
    _curious = _e(
        _pair(
            {"w_mul": 1.12, "h_mul": 1.15, "tilt": -4.0},
            {"top_lid": 0.40, "top_slant": -9.0},
        ),
        dx=1.2,
        dy=-0.8,
        head_angle=9.0,
    )
    register_emotion(
        EmotionDef(
            "idle_curious",
            2.6,
            False,
            ((0.0, _N), (0.20, _curious), (0.78, _curious), (1.0, _N)),
            allow_gaze=0.25,
        ),
        "idle",
        1.1,
    )
    _happy = _e(_same(w_mul=1.34, h_mul=0.88, bottom_arch=0.88), dy=-1.4, flash=0.18)
    register_emotion(
        EmotionDef(
            "idle_happy",
            2.0,
            False,
            ((0.0, _N), (0.22, _happy), (0.75, _happy), (1.0, _N)),
            allow_gaze=0.0,
            allow_blink=False,
        ),
        "idle",
        1.0,
    )
    _wink = _e(
        _pair(
            {"h_mul": 1.12},
            {"w_mul": 1.28, "h_mul": 0.84, "bottom_arch": 0.88, "tilt": -6.0},
        ),
        dy=-0.4,
        head_angle=-6.0,
        flash=0.12,
    )
    register_emotion(
        EmotionDef(
            "idle_wink",
            1.4,
            False,
            ((0.0, _N), (0.22, _wink), (0.72, _wink), (1.0, _N)),
            allow_gaze=0.0,
            allow_blink=False,
        ),
        "idle",
        0.75,
    )
    _dream = _e(_same(h_mul=0.95, top_lid=0.22), dx=4.0, dy=-2.6, head_angle=-6.0)
    register_emotion(
        EmotionDef(
            "idle_daydream",
            3.1,
            False,
            ((0.0, _N), (0.24, _dream), (0.76, _dream), (1.0, _N)),
            allow_gaze=0.0,
        ),
        "idle",
        0.85,
    )
    _perk = _e(_same(w_mul=1.18, h_mul=1.26), dy=-1.0, gap_mul=1.08, flash=0.22)
    register_emotion(
        EmotionDef(
            "idle_perk",
            1.4,
            False,
            ((0.0, _N), (0.20, _perk), (0.60, _perk), (1.0, _N)),
            allow_gaze=0.4,
            allow_blink=False,
        ),
        "idle",
        0.7,
    )
    _sleepy = _e(_same(h_mul=0.92, top_lid=0.58), dy=1.2, head_angle=4.0)
    _wake_snap = _e(_same(h_mul=1.14), dy=-0.4)
    register_emotion(
        EmotionDef(
            "idle_sleepy",
            3.6,
            False,
            (
                (0.0, _N),
                (0.30, _sleepy),
                (0.74, _sleepy),
                (0.88, _wake_snap),
                (1.0, _N),
            ),
            allow_gaze=0.1,
            allow_blink=False,
        ),
        "idle",
        0.55,
    )

    # ---- LISTENING (looping stances) ----
    _l1a = _e(_same(w_mul=1.06, h_mul=1.24), dy=0.6, head_angle=4.0)
    _l1b = _e(_same(w_mul=1.04, h_mul=1.20), dy=0.3, head_angle=-2.0)
    register_emotion(
        EmotionDef(
            "listen_attentive",
            3.0,
            True,
            ((0.0, _l1a), (0.5, _l1b), (1.0, _l1a)),
            allow_gaze=0.5,
        ),
        "listening",
        1.3,
    )
    _l2a = _e(
        _pair({"w_mul": 1.08, "h_mul": 1.28}, {"w_mul": 1.04, "h_mul": 1.16}),
        dy=0.2,
        head_angle=-6.0,
        gap_mul=0.95,
    )
    _l2b = _e(
        _pair({"w_mul": 1.06, "h_mul": 1.22}, {"w_mul": 1.04, "h_mul": 1.18}),
        dy=0.5,
        head_angle=-3.0,
        gap_mul=0.96,
    )
    register_emotion(
        EmotionDef(
            "listen_curious",
            3.2,
            True,
            ((0.0, _l2a), (0.5, _l2b), (1.0, _l2a)),
            allow_gaze=0.4,
        ),
        "listening",
        1.0,
    )
    _l3a = _e(
        _mir(w_mul=1.05, h_mul=1.18, top_lid=0.10, top_slant=6.0), dy=0.4, gap_mul=0.92
    )
    _l3b = _e(
        _mir(w_mul=1.06, h_mul=1.22, top_lid=0.06, top_slant=4.0), dy=0.2, gap_mul=0.94
    )
    register_emotion(
        EmotionDef(
            "listen_focused",
            2.6,
            True,
            ((0.0, _l3a), (0.5, _l3b), (1.0, _l3a)),
            allow_gaze=0.3,
        ),
        "listening",
        0.9,
    )

    # ---- THINKING (looping expressions) ----
    _t1a = _e(_same(h_mul=0.90, bottom_lid=0.16), dx=-4.2, dy=-2.4, head_angle=-6.0)
    _t1b = _e(_same(h_mul=0.92, bottom_lid=0.12), dx=4.2, dy=-2.2, head_angle=6.0)
    register_emotion(
        EmotionDef(
            "think_recall",
            3.0,
            True,
            ((0.0, _t1a), (0.5, _t1b), (1.0, _t1a)),
            allow_gaze=0.0,
        ),
        "thinking",
        1.2,
    )
    _t2l = _e(_same(h_mul=0.94), dx=-5.0, dy=-2.4, head_angle=-4.0)
    _t2r = _e(_same(h_mul=0.94), dx=5.0, dy=-2.0, head_angle=4.0)
    _t2d = _e(_same(h_mul=0.88, top_lid=0.16), dx=-2.6, dy=0.6, head_angle=3.0)
    register_emotion(
        EmotionDef(
            "think_dart",
            2.8,
            True,
            (
                (0.0, _t2l),
                (0.28, _t2l),
                (0.38, _t2r),
                (0.68, _t2r),
                (0.78, _t2d),
                (0.92, _t2d),
                (1.0, _t2l),
            ),
            allow_gaze=0.0,
            ease="snap",
        ),
        "thinking",
        1.2,
    )
    _t3a = _e(
        _pair({"h_mul": 0.96, "top_lid": 0.36, "top_slant": 10.0}, {"h_mul": 1.08}),
        dx=-2.0,
        dy=-1.6,
        head_angle=8.0,
    )
    _t3b = _e(
        _pair({"h_mul": 0.98, "top_lid": 0.28, "top_slant": 8.0}, {"h_mul": 1.06}),
        dx=2.5,
        dy=-1.8,
        head_angle=5.0,
    )
    register_emotion(
        EmotionDef(
            "think_ponder",
            3.4,
            True,
            ((0.0, _t3a), (0.5, _t3b), (1.0, _t3a)),
            allow_gaze=0.0,
        ),
        "thinking",
        1.0,
    )
    _t4a = _e(
        _mir(w_mul=1.06, h_mul=0.92, top_lid=0.24, top_slant=10.0, bottom_lid=0.22),
        dx=-1.5,
        dy=-1.2,
        gap_mul=0.88,
    )
    _t4b = _e(
        _mir(w_mul=1.06, h_mul=0.92, top_lid=0.20, top_slant=8.0, bottom_lid=0.18),
        dx=1.5,
        dy=-1.4,
        gap_mul=0.90,
    )
    register_emotion(
        EmotionDef(
            "think_squint_focus",
            2.8,
            True,
            ((0.0, _t4a), (0.5, _t4b), (1.0, _t4a)),
            allow_gaze=0.0,
        ),
        "thinking",
        0.9,
    )

    # ---- SPEAKING (looping moods, compact dx so text has plenty of room) ----
    _s1a = _e(
        _same(w_mul=1.14, h_mul=0.98, bottom_arch=0.34),
        dx=1.8,
        dy=-0.4,
        head_angle=-4.0,
    )
    _s1b = _e(
        _same(w_mul=1.10, h_mul=1.02, bottom_arch=0.26), dx=2.8, dy=-0.6, head_angle=4.0
    )
    register_emotion(
        EmotionDef(
            "speak_cheerful",
            2.4,
            True,
            ((0.0, _s1a), (0.5, _s1b), (1.0, _s1a)),
            allow_gaze=0.0,
        ),
        "speaking",
        1.2,
    )
    _s2a = _e(_same(w_mul=1.04, h_mul=1.06), dx=3.2, dy=-0.8, head_angle=4.0)
    _s2b = _e(
        _same(w_mul=1.06, h_mul=1.00, bottom_arch=0.18), dx=0.8, dy=0.4, head_angle=-4.0
    )
    register_emotion(
        EmotionDef(
            "speak_story",
            3.0,
            True,
            ((0.0, _s2a), (0.45, _s2a), (0.60, _s2b), (0.90, _s2b), (1.0, _s2a)),
            allow_gaze=0.0,
            ease="snap",
        ),
        "speaking",
        1.1,
    )
    _s3a = _e(
        _same(w_mul=1.06, h_mul=1.06, bottom_arch=0.16), dx=1.5, dy=-0.2, head_angle=2.0
    )
    _s3b = _e(
        _same(w_mul=1.04, h_mul=1.00, bottom_arch=0.12), dx=2.0, dy=0.3, head_angle=-2.0
    )
    register_emotion(
        EmotionDef(
            "speak_confident",
            2.6,
            True,
            ((0.0, _s3a), (0.5, _s3b), (1.0, _s3a)),
            allow_gaze=0.0,
        ),
        "speaking",
        1.0,
    )
    _s4a = _e(
        _pair(
            {"w_mul": 1.10, "h_mul": 1.05, "bottom_arch": 0.25},
            {"w_mul": 1.16, "h_mul": 0.92, "bottom_arch": 0.45},
        ),
        dx=1.8,
        dy=-0.3,
        head_angle=-6.0,
    )
    _s4b = _e(
        _pair(
            {"w_mul": 1.16, "h_mul": 0.92, "bottom_arch": 0.45},
            {"w_mul": 1.10, "h_mul": 1.05, "bottom_arch": 0.25},
        ),
        dx=2.6,
        dy=-0.3,
        head_angle=5.0,
    )
    register_emotion(
        EmotionDef(
            "speak_playful",
            2.8,
            True,
            ((0.0, _s4a), (0.5, _s4b), (1.0, _s4a)),
            allow_gaze=0.0,
        ),
        "speaking",
        0.85,
    )

    # ---- LOADING (looping startup animations) ----
    _ld1a = _e(_same(h_mul=0.90, top_lid=0.52), dx=-2.6, dy=0.6, head_angle=-4.0)
    _ld1b = _e(_same(h_mul=0.92, top_lid=0.34), dx=2.6, dy=0.2, head_angle=4.0)
    register_emotion(
        EmotionDef(
            "loading_drowsy",
            3.0,
            True,
            ((0.0, _ld1a), (0.5, _ld1b), (1.0, _ld1a)),
            allow_gaze=0.0,
        ),
        "loading",
        1.2,
    )
    _ld2l = _e(_same(h_mul=0.90, top_lid=0.22), dx=-5.0, head_angle=-3.0)
    _ld2c = _e(_same(h_mul=0.94, top_lid=0.14), dx=0.0, head_angle=0.0)
    _ld2r = _e(_same(h_mul=0.90, top_lid=0.22), dx=5.0, head_angle=3.0)
    register_emotion(
        EmotionDef(
            "loading_boot_scan",
            2.4,
            True,
            ((0.0, _ld2l), (0.35, _ld2c), (0.65, _ld2r), (1.0, _ld2l)),
            allow_gaze=0.0,
            ease="snap",
        ),
        "loading",
        1.0,
    )

    # ---- ERROR (looping resting poses after initial wince) ----
    _err_s2 = _e(
        _mir(h_mul=0.86, top_lid=0.40, top_slant=-20.0), dx=0.5, dy=1.8, head_angle=4.0
    )
    register_emotion(
        EmotionDef(
            "error_sad",
            2.8,
            True,
            ((0.0, _SAD), (0.5, _err_s2), (1.0, _SAD)),
            allow_gaze=0.0,
        ),
        "error",
        1.2,
    )
    _err_g2 = _e(
        _mir(h_mul=0.86, top_lid=0.48, top_slant=20.0, bottom_lid=0.18),
        dx=-0.8,
        dy=0.4,
        head_angle=-4.0,
    )
    register_emotion(
        EmotionDef(
            "error_grumpy",
            2.6,
            True,
            ((0.0, _GRUMPY), (0.5, _err_g2), (1.0, _GRUMPY)),
            allow_gaze=0.0,
        ),
        "error",
        1.0,
    )
    _err_d2 = _e(
        _pair(
            {"h_mul": 1.05, "tilt": -10.0},
            {"h_mul": 0.62, "tilt": 14.0, "top_lid": 0.25},
        ),
        dy=0.5,
        head_angle=5.0,
    )
    register_emotion(
        EmotionDef(
            "error_dizzy",
            2.4,
            True,
            ((0.0, _DIZZY), (0.5, _err_d2), (1.0, _DIZZY)),
            allow_gaze=0.0,
        ),
        "error",
        0.8,
    )

    # ---- TRANSITION & EVENT REACTIONS (one-shot) ----
    _wg_soft = _e(_same(w_mul=1.08, h_mul=1.12), dy=-0.5, flash=0.20)
    _wg_smile = _e(_same(w_mul=1.30, h_mul=0.90, bottom_arch=0.88), dy=-1.0, flash=0.14)
    register_emotion(
        EmotionDef(
            "wake_greet",
            1.65,
            False,
            (
                (0.0, _N),
                (0.25, _wg_soft),
                (0.50, _wg_smile),
                (0.76, _wg_smile),
                (1.0, _N),
            ),
            allow_gaze=0.0,
            allow_blink=False,
        )
    )
    _lp_peak = _e(_same(w_mul=1.10, h_mul=1.26), dy=-0.8, gap_mul=1.04, flash=0.20)
    register_emotion(
        EmotionDef(
            "listen_perk",
            0.65,
            False,
            ((0.0, _N), (0.45, _lp_peak), (1.0, _LISTEN)),
            allow_gaze=0.45,
            allow_blink=False,
        )
    )
    _eu_pop = _e(_same(w_mul=1.12, h_mul=1.18), dy=-1.0, flash=0.28)
    _eu_arc = _e(_same(w_mul=1.22, h_mul=0.96, bottom_arch=0.48), dy=-0.6, flash=0.14)
    register_emotion(
        EmotionDef(
            "think_eureka",
            0.75,
            False,
            ((0.0, _THINK), (0.38, _eu_pop), (0.68, _eu_arc), (1.0, _SPEAK)),
            allow_gaze=0.0,
            allow_blink=False,
        )
    )
    _ew_l = _e(
        _mir(h_mul=0.86, top_lid=0.46, top_slant=20.0, bottom_lid=0.20),
        dx=-4.2,
        head_angle=-7.0,
        flash=0.35,
    )
    _ew_r = _e(
        _mir(h_mul=0.86, top_lid=0.46, top_slant=20.0, bottom_lid=0.20),
        dx=4.2,
        head_angle=7.0,
        flash=0.20,
    )
    register_emotion(
        EmotionDef(
            "error_wince",
            1.15,
            False,
            (
                (0.0, _GRUMPY),
                (0.18, _ew_l),
                (0.38, _ew_r),
                (0.58, _ew_l),
                (0.76, _ew_r),
                (1.0, _GRUMPY),
            ),
            allow_gaze=0.0,
            allow_blink=False,
        )
    )
    register_emotion(
        EmotionDef(
            "wake_alert",
            0.75,
            False,
            ((0.0, _N), (0.35, _lp_peak), (0.72, _lp_peak), (1.0, _LISTEN)),
            allow_gaze=0.35,
            allow_blink=False,
        )
    )
    _sd_smile = _e(
        _same(w_mul=1.28, h_mul=0.88, bottom_arch=0.86),
        dx=1.4,
        dy=-0.8,
        head_angle=-4.0,
        flash=0.12,
    )
    register_emotion(
        EmotionDef(
            "speak_done_smile",
            1.2,
            False,
            ((0.0, _SPEAK), (0.28, _sd_smile), (0.74, _sd_smile), (1.0, _N)),
            allow_gaze=0.0,
            allow_blink=False,
        )
    )


_register_all()
