"""Idle and greeting/completion presets for the island eyes: pure data, no Qt."""

from __future__ import annotations

from typing import Callable

from friday.eye_geometry import EyeExpression
from friday.eye_presets_attention import LISTEN
from friday.eye_presets_response import SPEAK


def register_idle_presets(
    register: Callable[..., None],
    *,
    same,
    pair,
    expr,
    emotion_cls,
) -> None:
    """Register all idle micro-reactions and calm/greeting transitions."""
    neutral = EyeExpression()

    gl_l = expr(
        pair({"h_mul": 1.08}, {"h_mul": 0.94}), dx=-5.5, dy=-0.6, head_angle=-5.0
    )
    gl_r = expr(pair({"h_mul": 0.94}, {"h_mul": 1.08}), dx=5.5, dy=-0.6, head_angle=5.0)
    register(
        emotion_cls(
            "idle_glance_left",
            2.3,
            False,
            ((0.0, neutral), (0.18, gl_l), (0.78, gl_l), (1.0, neutral)),
            allow_gaze=0.0,
            ease="snap",
        ),
        "idle",
        1.3,
    )
    register(
        emotion_cls(
            "idle_glance_right",
            2.3,
            False,
            ((0.0, neutral), (0.18, gl_r), (0.78, gl_r), (1.0, neutral)),
            allow_gaze=0.0,
            ease="snap",
        ),
        "idle",
        1.3,
    )
    register(
        emotion_cls(
            "idle_look_around",
            3.4,
            False,
            (
                (0.0, neutral),
                (0.14, gl_l),
                (0.42, gl_l),
                (0.58, gl_r),
                (0.84, gl_r),
                (1.0, neutral),
            ),
            allow_gaze=0.0,
            ease="snap",
        ),
        "idle",
        1.0,
    )

    curious = expr(
        pair(
            {"w_mul": 1.12, "h_mul": 1.15, "tilt": -4.0},
            {"top_lid": 0.40, "top_slant": -9.0},
        ),
        dx=1.2,
        dy=-0.8,
        head_angle=9.0,
    )
    register(
        emotion_cls(
            "idle_curious",
            2.6,
            False,
            ((0.0, neutral), (0.20, curious), (0.78, curious), (1.0, neutral)),
            allow_gaze=0.25,
        ),
        "idle",
        1.1,
    )

    happy = expr(same(w_mul=1.34, h_mul=0.88, bottom_arch=0.88), dy=-1.4, flash=0.18)
    register(
        emotion_cls(
            "idle_happy",
            2.0,
            False,
            ((0.0, neutral), (0.22, happy), (0.75, happy), (1.0, neutral)),
            allow_gaze=0.0,
            allow_blink=False,
        ),
        "idle",
        1.0,
    )

    wink = expr(
        pair(
            {"h_mul": 1.12},
            {"w_mul": 1.28, "h_mul": 0.84, "bottom_arch": 0.88, "tilt": -6.0},
        ),
        dy=-0.4,
        head_angle=-6.0,
        flash=0.12,
    )
    register(
        emotion_cls(
            "idle_wink",
            1.4,
            False,
            ((0.0, neutral), (0.22, wink), (0.72, wink), (1.0, neutral)),
            allow_gaze=0.0,
            allow_blink=False,
        ),
        "idle",
        0.75,
    )

    dream = expr(same(h_mul=0.95, top_lid=0.22), dx=4.0, dy=-2.6, head_angle=-6.0)
    register(
        emotion_cls(
            "idle_daydream",
            3.1,
            False,
            ((0.0, neutral), (0.24, dream), (0.76, dream), (1.0, neutral)),
            allow_gaze=0.0,
        ),
        "idle",
        0.85,
    )

    perk = expr(same(w_mul=1.18, h_mul=1.26), dy=-1.0, gap_mul=1.08, flash=0.14)
    register(
        emotion_cls(
            "idle_perk",
            1.6,
            False,
            ((0.0, neutral), (0.20, perk), (0.60, perk), (1.0, neutral)),
            allow_gaze=0.4,
            allow_blink=False,
        ),
        "idle",
        0.7,
    )

    sleepy = expr(same(h_mul=0.92, top_lid=0.58), dy=1.2, head_angle=4.0)
    wake_snap = expr(same(h_mul=1.14), dy=-0.4)
    register(
        emotion_cls(
            "idle_sleepy",
            3.6,
            False,
            (
                (0.0, neutral),
                (0.30, sleepy),
                (0.74, sleepy),
                (0.88, wake_snap),
                (1.0, neutral),
            ),
            allow_gaze=0.1,
            allow_blink=False,
        ),
        "idle",
        0.55,
    )

    # Greeting & completion reactions
    wg_soft = expr(same(w_mul=1.08, h_mul=1.12), dy=-0.5, flash=0.20)
    wg_smile = expr(same(w_mul=1.30, h_mul=0.90, bottom_arch=0.88), dy=-1.0, flash=0.14)
    register(
        emotion_cls(
            "wake_greet",
            1.65,
            False,
            (
                (0.0, neutral),
                (0.25, wg_soft),
                (0.50, wg_smile),
                (0.76, wg_smile),
                (1.0, neutral),
            ),
            allow_gaze=0.0,
            allow_blink=False,
        )
    )
    lp_peak = expr(same(w_mul=1.10, h_mul=1.26), dy=-0.8, gap_mul=1.04, flash=0.20)
    register(
        emotion_cls(
            "wake_alert",
            0.75,
            False,
            ((0.0, neutral), (0.35, lp_peak), (0.72, lp_peak), (1.0, LISTEN)),
            allow_gaze=0.35,
            allow_blink=False,
        )
    )
    sd_smile = expr(
        same(w_mul=1.28, h_mul=0.88, bottom_arch=0.86),
        dx=1.4,
        dy=-0.8,
        head_angle=-4.0,
        flash=0.12,
    )
    register(
        emotion_cls(
            "speak_done_smile",
            1.2,
            False,
            ((0.0, SPEAK), (0.28, sd_smile), (0.74, sd_smile), (1.0, neutral)),
            allow_gaze=0.0,
            allow_blink=False,
        )
    )
