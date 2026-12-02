"""Choreography engine for living island eyes: emotions, blinks, transitions, speech/mic."""

from __future__ import annotations

import math
import random

from friday.eye_catalog import (
    EMOTIONS,
    EVENT_REACTIONS,
    STATE_POOLS,
    TRANSITIONS,
    EmotionDef,
    EmotionSlot,
    sample_emotion,
)
from friday.eye_geometry import (
    EyeExpression,
    EyeSide,
    blend_eye_expression,
)
from friday.eye_groove import GroovePose
from friday.island_logic import blend_factor, smoothstep

BLINK_MIN_GAP = 2.2
BLINK_MAX_GAP = 5.8
BLINK_DOUBLE_CHANCE = 0.22
BLINK_DOUBLE_GAP = 0.22
BLINK_SECONDS = 0.16
BLINK_DEPTH = 0.85
NO_BLINK_STATES = frozenset({"listening", "error"})

IDLE_MIN_GAP = 3.0
IDLE_MAX_GAP = 6.8
STANCE_SWITCH_CYCLES = 1  # switch looping stance after this many full cycles
TRANSITION_BLEND_SECONDS = 0.34
INTERRUPT_BLEND_SECONDS = 0.24
GAZE_BLEND_RATE = 8.0
CHUNK_DECAY_RATE = 7.0
MIC_ATTACK_RATE = 18.0
MIC_DECAY_RATE = 6.0

CURSOR_GAZE_X = 10.0
CURSOR_GAZE_UP = 3.5
CURSOR_GAZE_DOWN = 4.0
CURSOR_GAP_SQUEEZE = 0.12
CURSOR_PERSPECTIVE = 0.08
EYE_SPEAK_GROW = 0.12
MAX_DT = 0.1


def _clamp(value: float, lo: float, hi: float) -> float:
    return lo if value < lo else hi if value > hi else value


def _pick_weighted(
    rng: random.Random,
    pool: tuple[EmotionSlot, ...],
    avoid: str | None = None,
) -> str:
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


class EyeEmotionEngine:
    """Drives multi-emotion eye animations, organic blinking, and live reactions."""

    def __init__(self, seed: int | None = None) -> None:
        self._rng = random.Random(seed)
        self._state = "idle"
        self._now = 0.0
        self.reset()

    @property
    def state(self) -> str:
        return self._state

    @property
    def active_emotion(self) -> str | None:
        if self._reaction is not None:
            return self._reaction.name
        if self._stance is not None:
            return self._stance.name
        return None

    def _target_allow_gaze(self) -> float:
        if self._reaction is not None:
            return self._reaction.allow_gaze
        if self._stance is not None:
            return self._stance.allow_gaze
        return 1.0

    @property
    def allow_gaze(self) -> float:
        return self._gaze_weight

    @property
    def expression(self) -> EyeExpression:
        return self._current_with_layers()

    def reset(self) -> None:
        """Return immediately to calm baseline while keeping the random generator."""
        self._stance: EmotionDef | None = None
        self._stance_t = 0.0
        self._stance_cycles = 0
        self._last_stance_name: str | None = None
        self._reaction: EmotionDef | None = None
        self._reaction_t = 0.0
        self._last_idle_name: str | None = None
        self._next_idle_at = self._now + self._rng.uniform(IDLE_MIN_GAP, IDLE_MAX_GAP)
        self._blend_from: EyeExpression | None = None
        self._blend_k = 1.0
        self._blend_duration = TRANSITION_BLEND_SECONDS
        self._gaze_weight = 1.0 if self._state == "idle" else self._target_allow_gaze()
        self._blink_t = -1.0
        self._pending_double = False
        self._next_blink_at = self._now + self._rng.uniform(
            BLINK_MIN_GAP, BLINK_MAX_GAP
        )
        self._mic_level = 0.0
        self._target_mic = 0.0
        self._chunk_energy = 0.0
        self._chunk_side = 1.0
        if self._state != "idle":
            self._pick_stance(self._state)

    def set_state(self, new_state: str) -> None:
        if new_state == self._state:
            return
        prev_expr = self._raw_expression()
        prev_state = self._state
        self._state = new_state

        if new_state != "listening":
            self._target_mic = 0.0
        if new_state != "speaking":
            self._chunk_energy = 0.0

        transition_name = TRANSITIONS.get((prev_state, new_state)) or TRANSITIONS.get(
            ("*", new_state)
        )
        self._reaction = EMOTIONS.get(transition_name) if transition_name else None
        self._reaction_t = 0.0

        if new_state == "idle":
            self._stance = None
            self._stance_t = 0.0
            self._stance_cycles = 0
            gap = self._rng.uniform(IDLE_MIN_GAP, IDLE_MAX_GAP)
            offset = self._reaction.duration if self._reaction is not None else 0.0
            self._next_idle_at = self._now + offset + gap
        else:
            self._pick_stance(new_state)

        self._start_blend(prev_expr)

    def trigger_event(self, event_name: str) -> None:
        """Start a named one-shot reaction from `EVENT_REACTIONS` if registered."""
        emotion_name = EVENT_REACTIONS.get(event_name)
        emotion = EMOTIONS.get(emotion_name) if emotion_name else None
        if emotion is None:
            return
        self._start_blend(self._raw_expression())
        self._reaction = emotion
        self._reaction_t = 0.0

    def interrupt_idle(self) -> None:
        """Smoothly yield any running idle reaction when the user interacts (e.g. cursor)."""
        if self._state != "idle" or self._reaction is None:
            return
        self._start_blend(self._raw_expression(), duration=INTERRUPT_BLEND_SECONDS)
        self._reaction = None
        self._reaction_t = 0.0
        self._next_idle_at = self._now + self._rng.uniform(IDLE_MIN_GAP, IDLE_MAX_GAP)

    def on_speech_chunk(self, seconds: float = 0.5) -> None:
        """Kick a subtle lively phrase accent on a new spoken chunk."""
        if self._state != "speaking":
            return
        self._chunk_side = -self._chunk_side
        self._chunk_energy = _clamp(0.75 + 0.25 * min(max(seconds, 0.1), 1.5), 0.5, 1.0)

    def set_mic_level(self, level: float) -> None:
        """Update live microphone loudness 0..1 (used while listening)."""
        self._target_mic = _clamp(float(level), 0.0, 1.0)

    def tick(
        self,
        dt: float,
        now: float,
        *,
        gaze_active: bool = False,
        music_active: bool = False,
        expanded: bool = False,
    ) -> None:
        self._now = now
        if dt <= 0.0:
            return
        dt = min(dt, MAX_DT)

        if self._blend_k < 1.0:
            self._blend_k = min(1.0, self._blend_k + dt / self._blend_duration)
            if self._blend_k >= 1.0:
                self._blend_from = None

        if self._reaction is not None:
            self._reaction_t += dt
            if not self._reaction.loop and self._reaction_t >= self._reaction.duration:
                self._start_blend(self._raw_expression())
                self._reaction = None
                self._reaction_t = 0.0
                self._stance_t = 0.0
                if self._state == "idle":
                    self._next_idle_at = now + self._rng.uniform(
                        IDLE_MIN_GAP, IDLE_MAX_GAP
                    )

        if self._stance is not None:
            self._stance_t += dt
            if self._stance.loop and self._stance_t >= self._stance.duration:
                self._stance_t %= self._stance.duration
                self._stance_cycles += 1
                pool = STATE_POOLS.get(self._state, ())
                if self._stance_cycles >= STANCE_SWITCH_CYCLES and len(pool) > 1:
                    self._start_blend(self._raw_expression())
                    self._pick_stance(self._state)

        can_idle = (
            self._state == "idle"
            and self._reaction is None
            and not gaze_active
            and not music_active
            and not expanded
        )
        if can_idle and now >= self._next_idle_at:
            pool = STATE_POOLS.get("idle", ())
            if pool:
                name = _pick_weighted(self._rng, pool, self._last_idle_name)
                self._last_idle_name = name
                self._start_blend(self._raw_expression())
                self._reaction = EMOTIONS[name]
                self._reaction_t = 0.0
        elif not can_idle and self._state == "idle" and self._reaction is None:
            # Delay idle distractions while user is actively moving cursor or dancing.
            min_next = now + 1.8
            if self._next_idle_at < min_next:
                self._next_idle_at = min_next

        target_ag = self._target_allow_gaze()
        self._gaze_weight += (target_ag - self._gaze_weight) * blend_factor(
            dt, GAZE_BLEND_RATE
        )
        if abs(target_ag - self._gaze_weight) < 1e-3:
            self._gaze_weight = target_ag
        self._step_blink(dt, now)
        self._step_live_layers(dt)

    def _pick_stance(self, state: str) -> None:
        pool = STATE_POOLS.get(state, ())
        if not pool:
            self._stance = None
            return
        name = _pick_weighted(self._rng, pool, self._last_stance_name)
        self._last_stance_name = name
        self._stance = EMOTIONS[name]
        self._stance_t = 0.0
        self._stance_cycles = 0

    def _start_blend(
        self, prev_expr: EyeExpression, duration: float = TRANSITION_BLEND_SECONDS
    ) -> None:
        self._blend_from = prev_expr
        self._blend_duration = max(0.05, duration)
        self._blend_k = 0.0

    def _step_blink(self, dt: float, now: float) -> None:
        if self._blink_t >= 0.0:
            self._blink_t += dt
            if self._blink_t >= BLINK_SECONDS:
                self._blink_t = -1.0
                if self._pending_double:
                    self._pending_double = False
                    self._next_blink_at = now + BLINK_DOUBLE_GAP
                else:
                    self._next_blink_at = now + self._rng.uniform(
                        BLINK_MIN_GAP, BLINK_MAX_GAP
                    )
            return

        allow = self._state not in NO_BLINK_STATES
        if self._reaction is not None and not self._reaction.allow_blink:
            allow = False
        elif self._stance is not None and not self._stance.allow_blink:
            allow = False

        if not allow:
            if now >= self._next_blink_at:
                self._next_blink_at = now + 0.8
            return

        if now >= self._next_blink_at:
            self._blink_t = 0.0
            self._pending_double = self._rng.random() < BLINK_DOUBLE_CHANCE

    def _step_live_layers(self, dt: float) -> None:
        mic_target = self._target_mic if self._state == "listening" else 0.0
        mic_rate = MIC_ATTACK_RATE if mic_target > self._mic_level else MIC_DECAY_RATE
        self._mic_level += (mic_target - self._mic_level) * blend_factor(dt, mic_rate)
        if mic_target == 0.0 and self._mic_level < 1e-3:
            self._mic_level = 0.0

        if self._chunk_energy > 0.0:
            self._chunk_energy *= math.exp(-dt * CHUNK_DECAY_RATE)
            if self._chunk_energy < 1e-3:
                self._chunk_energy = 0.0

    def _raw_expression(self) -> EyeExpression:
        if self._reaction is not None:
            target = sample_emotion(
                self._reaction, self._reaction_t / self._reaction.duration
            )
        elif self._stance is not None:
            target = sample_emotion(
                self._stance, self._stance_t / self._stance.duration
            )
        else:
            target = EyeExpression()

        if self._blend_from is not None and self._blend_k < 1.0:
            return blend_eye_expression(
                self._blend_from, target, smoothstep(self._blend_k)
            )
        return target

    def _blink_mul(self) -> float:
        if self._blink_t < 0.0:
            return 1.0
        return 1.0 - BLINK_DEPTH * math.sin(math.pi * self._blink_t / BLINK_SECONDS)

    def _current_with_layers(self) -> EyeExpression:
        expr = self._raw_expression()
        blink = self._blink_mul()
        mic = self._mic_level if self._state == "listening" else 0.0
        chunk = self._chunk_energy if self._state == "speaking" else 0.0

        w_boost = 1.0 + 0.12 * mic + 0.05 * chunk
        h_boost = blink * (1.0 + 0.16 * mic + 0.09 * chunk)
        dx = expr.dx + 0.6 * self._chunk_side * chunk
        dy = expr.dy + 0.8 * mic - 0.6 * chunk
        head_angle = expr.head_angle + 4.5 * self._chunk_side * chunk
        flash = _clamp(expr.flash + 0.24 * mic + 0.08 * chunk, 0.0, 1.0)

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
            dx=dx,
            dy=dy,
            head_angle=head_angle,
            flash=flash,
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
