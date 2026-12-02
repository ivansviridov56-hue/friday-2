"""Attention and thinking eye presets (listening, thinking): pure data, no Qt."""

from __future__ import annotations

from typing import Callable

from friday.eye_geometry import EyeExpression, EyeSide

THINK = EyeExpression(left=EyeSide(h_mul=0.92), right=EyeSide(h_mul=0.92), dy=-1.8)
LISTEN = EyeExpression(
    left=EyeSide(h_mul=1.22, w_mul=1.04), right=EyeSide(h_mul=1.22, w_mul=1.04)
)


def register_attention_presets(
    register: Callable[..., None],
    *,
    same,
    mir,
    pair,
    expr,
    emotion_cls,
) -> None:
    """Register listening and thinking stances plus entry transitions."""
    neutral = EyeExpression()

    # Listening
    l1a = expr(same(w_mul=1.06, h_mul=1.24), dy=0.6, head_angle=4.0)
    l1b = expr(same(w_mul=1.04, h_mul=1.20), dy=0.3, head_angle=-2.0)
    register(
        emotion_cls(
            "listen_attentive",
            3.0,
            True,
            ((0.0, l1a), (0.5, l1b), (1.0, l1a)),
            allow_gaze=0.5,
        ),
        "listening",
        1.3,
    )
    l2a = expr(
        pair({"w_mul": 1.08, "h_mul": 1.28}, {"w_mul": 1.04, "h_mul": 1.16}),
        dy=0.2,
        head_angle=-6.0,
        gap_mul=0.95,
    )
    l2b = expr(
        pair({"w_mul": 1.06, "h_mul": 1.22}, {"w_mul": 1.04, "h_mul": 1.18}),
        dy=0.5,
        head_angle=-3.0,
        gap_mul=0.96,
    )
    register(
        emotion_cls(
            "listen_curious",
            3.2,
            True,
            ((0.0, l2a), (0.5, l2b), (1.0, l2a)),
            allow_gaze=0.4,
        ),
        "listening",
        1.0,
    )
    l3a = expr(
        mir(w_mul=1.05, h_mul=1.18, top_lid=0.10, top_slant=6.0), dy=0.4, gap_mul=0.92
    )
    l3b = expr(
        mir(w_mul=1.06, h_mul=1.22, top_lid=0.06, top_slant=4.0), dy=0.2, gap_mul=0.94
    )
    register(
        emotion_cls(
            "listen_focused",
            2.6,
            True,
            ((0.0, l3a), (0.5, l3b), (1.0, l3a)),
            allow_gaze=0.3,
        ),
        "listening",
        0.9,
    )

    # Thinking
    t1a = expr(same(h_mul=0.90, bottom_lid=0.16), dx=-4.2, dy=-2.4, head_angle=-6.0)
    t1b = expr(same(h_mul=0.92, bottom_lid=0.12), dx=4.2, dy=-2.2, head_angle=6.0)
    register(
        emotion_cls(
            "think_recall",
            3.0,
            True,
            ((0.0, t1a), (0.5, t1b), (1.0, t1a)),
            allow_gaze=0.0,
        ),
        "thinking",
        1.2,
    )
    t2l = expr(same(h_mul=0.94), dx=-5.0, dy=-2.4, head_angle=-4.0)
    t2r = expr(same(h_mul=0.94), dx=5.0, dy=-2.0, head_angle=4.0)
    t2d = expr(same(h_mul=0.88, top_lid=0.16), dx=-2.6, dy=0.6, head_angle=3.0)
    register(
        emotion_cls(
            "think_dart",
            2.8,
            True,
            (
                (0.0, t2l),
                (0.28, t2l),
                (0.38, t2r),
                (0.68, t2r),
                (0.78, t2d),
                (0.92, t2d),
                (1.0, t2l),
            ),
            allow_gaze=0.0,
            ease="snap",
        ),
        "thinking",
        1.2,
    )
    t3a = expr(
        pair({"h_mul": 0.96, "top_lid": 0.36, "top_slant": 10.0}, {"h_mul": 1.08}),
        dx=-2.0,
        dy=-1.6,
        head_angle=8.0,
    )
    t3b = expr(
        pair({"h_mul": 0.98, "top_lid": 0.28, "top_slant": 8.0}, {"h_mul": 1.06}),
        dx=2.5,
        dy=-1.8,
        head_angle=5.0,
    )
    register(
        emotion_cls(
            "think_ponder",
            3.4,
            True,
            ((0.0, t3a), (0.5, t3b), (1.0, t3a)),
            allow_gaze=0.0,
        ),
        "thinking",
        1.0,
    )
    t4a = expr(
        mir(w_mul=1.06, h_mul=0.92, top_lid=0.24, top_slant=10.0, bottom_lid=0.22),
        dx=-1.5,
        dy=-1.2,
        gap_mul=0.88,
    )
    t4b = expr(
        mir(w_mul=1.06, h_mul=0.92, top_lid=0.20, top_slant=8.0, bottom_lid=0.18),
        dx=1.5,
        dy=-1.4,
        gap_mul=0.90,
    )
    register(
        emotion_cls(
            "think_squint_focus",
            2.8,
            True,
            ((0.0, t4a), (0.5, t4b), (1.0, t4a)),
            allow_gaze=0.0,
        ),
        "thinking",
        0.9,
    )

    # Transitions
    lp_peak = expr(same(w_mul=1.10, h_mul=1.26), dy=-0.8, gap_mul=1.04, flash=0.20)
    register(
        emotion_cls(
            "listen_perk",
            0.65,
            False,
            ((0.0, neutral), (0.45, lp_peak), (1.0, LISTEN)),
            allow_gaze=0.45,
            allow_blink=False,
        )
    )
