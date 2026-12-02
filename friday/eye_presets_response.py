"""Speaking, loading, and error eye presets: pure data, no Qt."""

from __future__ import annotations

from typing import Callable

from friday.eye_geometry import EyeExpression, EyeSide
from friday.eye_presets_attention import THINK

SPEAK = EyeExpression(left=EyeSide(h_mul=1.0), right=EyeSide(h_mul=1.0))


def register_response_presets(
    register: Callable[..., None],
    *,
    same,
    mir,
    pair,
    expr,
    emotion_cls,
) -> None:
    """Register speaking, loading, error presets and related transitions."""
    # Speaking
    s1a = expr(
        same(w_mul=1.14, h_mul=0.98, bottom_arch=0.34), dx=1.8, dy=-0.4, head_angle=-4.0
    )
    s1b = expr(
        same(w_mul=1.10, h_mul=1.02, bottom_arch=0.26), dx=2.8, dy=-0.6, head_angle=4.0
    )
    register(
        emotion_cls(
            "speak_cheerful",
            2.4,
            True,
            ((0.0, s1a), (0.5, s1b), (1.0, s1a)),
            allow_gaze=0.0,
        ),
        "speaking",
        1.2,
    )
    s2a = expr(same(w_mul=1.04, h_mul=1.06), dx=3.2, dy=-0.8, head_angle=4.0)
    s2b = expr(
        same(w_mul=1.06, h_mul=1.00, bottom_arch=0.18), dx=0.8, dy=0.4, head_angle=-4.0
    )
    register(
        emotion_cls(
            "speak_story",
            3.0,
            True,
            ((0.0, s2a), (0.45, s2a), (0.60, s2b), (0.90, s2b), (1.0, s2a)),
            allow_gaze=0.0,
            ease="snap",
        ),
        "speaking",
        1.1,
    )
    s3a = expr(
        same(w_mul=1.06, h_mul=1.06, bottom_arch=0.16), dx=1.5, dy=-0.2, head_angle=2.0
    )
    s3b = expr(
        same(w_mul=1.04, h_mul=1.00, bottom_arch=0.12), dx=2.0, dy=0.3, head_angle=-2.0
    )
    register(
        emotion_cls(
            "speak_confident",
            2.6,
            True,
            ((0.0, s3a), (0.5, s3b), (1.0, s3a)),
            allow_gaze=0.0,
        ),
        "speaking",
        1.0,
    )
    s4a = expr(
        pair(
            {"w_mul": 1.10, "h_mul": 1.05, "bottom_arch": 0.25},
            {"w_mul": 1.16, "h_mul": 0.92, "bottom_arch": 0.45},
        ),
        dx=1.8,
        dy=-0.3,
        head_angle=-6.0,
    )
    s4b = expr(
        pair(
            {"w_mul": 1.16, "h_mul": 0.92, "bottom_arch": 0.45},
            {"w_mul": 1.10, "h_mul": 1.05, "bottom_arch": 0.25},
        ),
        dx=2.6,
        dy=-0.3,
        head_angle=5.0,
    )
    register(
        emotion_cls(
            "speak_playful",
            2.8,
            True,
            ((0.0, s4a), (0.5, s4b), (1.0, s4a)),
            allow_gaze=0.0,
        ),
        "speaking",
        0.85,
    )

    # Loading
    ld1a = expr(same(h_mul=0.90, top_lid=0.52), dx=-2.6, dy=0.6, head_angle=-4.0)
    ld1b = expr(same(h_mul=0.92, top_lid=0.34), dx=2.6, dy=0.2, head_angle=4.0)
    register(
        emotion_cls(
            "loading_drowsy",
            3.0,
            True,
            ((0.0, ld1a), (0.5, ld1b), (1.0, ld1a)),
            allow_gaze=0.0,
        ),
        "loading",
        1.2,
    )
    ld2l = expr(same(h_mul=0.90, top_lid=0.22), dx=-5.0, head_angle=-3.0)
    ld2c = expr(same(h_mul=0.94, top_lid=0.14), dx=0.0, head_angle=0.0)
    ld2r = expr(same(h_mul=0.90, top_lid=0.22), dx=5.0, head_angle=3.0)
    register(
        emotion_cls(
            "loading_boot_scan",
            2.4,
            True,
            ((0.0, ld2l), (0.35, ld2c), (0.65, ld2r), (1.0, ld2l)),
            allow_gaze=0.0,
            ease="snap",
        ),
        "loading",
        1.0,
    )

    # Error
    sad1 = expr(mir(h_mul=0.88, top_lid=0.36, top_slant=-18.0), dy=1.4)
    sad2 = expr(
        mir(h_mul=0.86, top_lid=0.40, top_slant=-20.0), dx=0.5, dy=1.8, head_angle=4.0
    )
    register(
        emotion_cls(
            "error_sad",
            2.8,
            True,
            ((0.0, sad1), (0.5, sad2), (1.0, sad1)),
            allow_gaze=0.0,
        ),
        "error",
        1.2,
    )
    grumpy = expr(
        mir(h_mul=0.88, top_lid=0.44, top_slant=18.0, bottom_lid=0.16), dy=0.5
    )
    grumpy2 = expr(
        mir(h_mul=0.86, top_lid=0.48, top_slant=20.0, bottom_lid=0.18),
        dx=-0.8,
        dy=0.4,
        head_angle=-4.0,
    )
    register(
        emotion_cls(
            "error_grumpy",
            2.6,
            True,
            ((0.0, grumpy), (0.5, grumpy2), (1.0, grumpy)),
            allow_gaze=0.0,
        ),
        "error",
        1.0,
    )
    dizzy1 = expr(
        pair(
            {"h_mul": 0.62, "tilt": 14.0, "top_lid": 0.25},
            {"h_mul": 1.05, "tilt": -10.0},
        ),
        dy=0.4,
    )
    dizzy2 = expr(
        pair(
            {"h_mul": 1.05, "tilt": -10.0},
            {"h_mul": 0.62, "tilt": 14.0, "top_lid": 0.25},
        ),
        dy=0.5,
        head_angle=5.0,
    )
    register(
        emotion_cls(
            "error_dizzy",
            2.4,
            True,
            ((0.0, dizzy1), (0.5, dizzy2), (1.0, dizzy1)),
            allow_gaze=0.0,
        ),
        "error",
        0.8,
    )

    # Transitions
    eu_pop = expr(same(w_mul=1.12, h_mul=1.18), dy=-1.0, flash=0.28)
    eu_arc = expr(same(w_mul=1.22, h_mul=0.96, bottom_arch=0.48), dy=-0.6, flash=0.14)
    register(
        emotion_cls(
            "think_eureka",
            0.75,
            False,
            ((0.0, THINK), (0.38, eu_pop), (0.68, eu_arc), (1.0, SPEAK)),
            allow_gaze=0.0,
            allow_blink=False,
        )
    )
    ew_l = expr(
        mir(h_mul=0.86, top_lid=0.46, top_slant=20.0, bottom_lid=0.20),
        dx=-4.2,
        head_angle=-7.0,
        flash=0.35,
    )
    ew_r = expr(
        mir(h_mul=0.86, top_lid=0.46, top_slant=20.0, bottom_lid=0.20),
        dx=4.2,
        head_angle=7.0,
        flash=0.20,
    )
    register(
        emotion_cls(
            "error_wince",
            1.15,
            False,
            (
                (0.0, grumpy),
                (0.18, ew_l),
                (0.38, ew_r),
                (0.58, ew_l),
                (0.76, ew_r),
                (1.0, grumpy),
            ),
            allow_gaze=0.0,
            allow_blink=False,
        )
    )
