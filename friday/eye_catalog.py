"""Declarative emotion catalog and keyframe sampler for the island eyes: no Qt."""

from __future__ import annotations

from typing import Any, NamedTuple
import random

from friday.eye_geometry import (
    EyeExpression,
    EyeSide,
    blend_eye_expression,
)
from friday.eye_presets_idle import register_idle_presets
from friday.eye_presets_attention import register_attention_presets
from friday.eye_presets_response import register_response_presets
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
    right = left._replace(dx=-left.dx, tilt=-left.tilt, top_slant=-left.top_slant)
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
    u = progress % 1.0 if emotion.loop else min(max(progress, 0.0), 1.0)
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


def pick_weighted(
    rng: random.Random,
    pool: tuple[EmotionSlot, ...],
    avoid: str | None = None,
) -> str:
    """Choose an emotion name from `pool` by weight, avoiding `avoid` if possible."""
    candidates = (
        [s for s in pool if s.name != avoid] if len(pool) > 1 and avoid else list(pool)
    )
    total = sum(s.weight for s in candidates)
    if total <= 0.0:
        return candidates[0].name
    roll = rng.uniform(0.0, total)
    acc = 0.0
    for slot in candidates:
        acc += slot.weight
        if roll <= acc:
            return slot.name
    return candidates[-1].name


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


register_attention_presets(
    register_emotion, same=_same, mir=_mir, pair=_pair, expr=_e, emotion_cls=EmotionDef
)
register_response_presets(
    register_emotion, same=_same, mir=_mir, pair=_pair, expr=_e, emotion_cls=EmotionDef
)
register_idle_presets(
    register_emotion, same=_same, pair=_pair, expr=_e, emotion_cls=EmotionDef
)
