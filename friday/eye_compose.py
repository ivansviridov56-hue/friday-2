"""Voice-level modulation and final eye-layer composition: pure logic, no Qt."""

from __future__ import annotations

import math

from friday.eye_geometry import EyeExpression, EyeSide
from friday.eye_groove import GroovePose
from friday.island_logic import blend_factor

CHUNK_DECAY_RATE = 7.0
MIC_ATTACK_RATE = 18.0
MIC_DECAY_RATE = 6.0

CURSOR_GAZE_X = 10.0
CURSOR_GAZE_UP = 3.5
CURSOR_GAZE_DOWN = 4.0
CURSOR_GAP_SQUEEZE = 0.12
CURSOR_PERSPECTIVE = 0.08
EYE_SPEAK_GROW = 0.12


def _clamp(value: float, lo: float, hi: float) -> float:
    return lo if value < lo else hi if value > hi else value


class VoiceMotion:
    """Tracks smoothed mic loudness while listening and phrase-chunk cadence while speaking."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self._mic_level = 0.0
        self._target_mic = 0.0
        self._chunk_energy = 0.0
        self._chunk_side = 1.0

    def clear_state_targets(self, state: str) -> None:
        if state != "listening":
            self._target_mic = 0.0
        if state != "speaking":
            self._chunk_energy = 0.0

    def set_mic_level(self, level: float) -> None:
        self._target_mic = _clamp(float(level), 0.0, 1.0)

    def on_speech_chunk(self, state: str, seconds: float = 0.5) -> None:
        if state != "speaking":
            return
        self._chunk_side = -self._chunk_side
        self._chunk_energy = _clamp(0.75 + 0.25 * min(max(seconds, 0.1), 1.5), 0.5, 1.0)

    def tick(self, dt: float, state: str) -> None:
        if dt <= 0.0:
            return
        mic_target = self._target_mic if state == "listening" else 0.0
        mic_rate = MIC_ATTACK_RATE if mic_target > self._mic_level else MIC_DECAY_RATE
        self._mic_level += (mic_target - self._mic_level) * blend_factor(dt, mic_rate)
        if mic_target == 0.0 and self._mic_level < 1e-3:
            self._mic_level = 0.0

        if self._chunk_energy > 0.0:
            self._chunk_energy *= math.exp(-dt * CHUNK_DECAY_RATE)
            if self._chunk_energy < 1e-3:
                self._chunk_energy = 0.0

    def apply(self, expr: EyeExpression, state: str, blink_mul: float) -> EyeExpression:
        mic = self._mic_level if state == "listening" else 0.0
        chunk = self._chunk_energy if state == "speaking" else 0.0

        w_boost = 1.0 + 0.12 * mic + 0.05 * chunk
        h_boost = blink_mul * (1.0 + 0.16 * mic + 0.09 * chunk)
        left = expr.left._replace(
            w_mul=expr.left.w_mul * w_boost,
            h_mul=expr.left.h_mul * h_boost,
        )
        right = expr.right._replace(
            w_mul=expr.right.w_mul * w_boost,
            h_mul=expr.right.h_mul * h_boost,
        )
        return expr._replace(
            left=left,
            right=right,
            dx=expr.dx + 0.6 * self._chunk_side * chunk,
            dy=expr.dy + 0.8 * mic - 0.6 * chunk,
            head_angle=expr.head_angle + 4.5 * self._chunk_side * chunk,
            flash=_clamp(expr.flash + 0.24 * mic + 0.08 * chunk, 0.0, 1.0),
        )


def compose_eye_expression(
    base: EyeExpression,
    state: str,
    pulse: float = 0.0,
    gaze: tuple[float, float] = (0.0, 0.0),
    groove: GroovePose = GroovePose(),
    allow_gaze: float = 1.0,
) -> EyeExpression:
    """Layer speaking pulse, cursor gaze, and music groove onto an emotion pose."""
    ag = _clamp(allow_gaze, 0.0, 1.0)
    nx = _clamp(gaze[0], -1.0, 1.0) * ag
    ny = _clamp(gaze[1], -1.0, 1.0) * ag
    speak_mul = (
        1.0 + EYE_SPEAK_GROW * _clamp(pulse, 0.0, 1.0) if state == "speaking" else 1.0
    )

    gx = CURSOR_GAZE_X * nx
    gy = (CURSOR_GAZE_DOWN if ny >= 0.0 else CURSOR_GAZE_UP) * ny
    gap_mul = base.gap_mul * (1.0 - CURSOR_GAP_SQUEEZE * abs(nx))

    left = EyeSide(
        dx=base.left.dx,
        dy=base.left.dy,
        w_mul=base.left.w_mul * groove.w_mul_l,
        h_mul=base.left.h_mul
        * speak_mul
        * (1.0 - CURSOR_PERSPECTIVE * nx)
        * groove.h_mul_l,
        tilt=base.left.tilt,
        top_lid=base.left.top_lid,
        top_slant=base.left.top_slant,
        bottom_lid=base.left.bottom_lid,
        bottom_arch=base.left.bottom_arch,
        corner_r=base.left.corner_r,
    )
    right = EyeSide(
        dx=base.right.dx,
        dy=base.right.dy,
        w_mul=base.right.w_mul * groove.w_mul_r,
        h_mul=base.right.h_mul
        * speak_mul
        * (1.0 + CURSOR_PERSPECTIVE * nx)
        * groove.h_mul_r,
        tilt=base.right.tilt,
        top_lid=base.right.top_lid,
        top_slant=base.right.top_slant,
        bottom_lid=base.right.bottom_lid,
        bottom_arch=base.right.bottom_arch,
        corner_r=base.right.corner_r,
    )
    return EyeExpression(
        left=left,
        right=right,
        dx=base.dx + gx + groove.dx,
        dy=base.dy + gy + groove.dy,
        gap_mul=gap_mul,
        head_angle=base.head_angle + groove.angle,
        flash=_clamp(max(base.flash, groove.flash), 0.0, 1.0),
    )
