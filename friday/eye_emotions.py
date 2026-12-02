"""Choreography engine for living island eyes: emotions, transitions, sleep, blinks."""

from __future__ import annotations

import random

from friday.eye_blink import OrganicBlinker
from friday.eye_catalog import (
    EMOTIONS,
    EVENT_REACTIONS,
    STATE_POOLS,
    TRANSITIONS,
    EmotionDef,
    pick_weighted,
    sample_emotion,
)
from friday.eye_compose import VoiceMotion, compose_eye_expression
from friday.eye_geometry import EyeExpression, blend_eye_expression
from friday.eye_sleep import EyeSleep
from friday.island_logic import blend_factor, smoothstep

NO_BLINK_STATES = frozenset({"listening", "error"})
IDLE_MIN_GAP = 3.0
IDLE_MAX_GAP = 6.8
STANCE_SWITCH_CYCLES = 1
TRANSITION_BLEND_SECONDS = 0.34
INTERRUPT_BLEND_SECONDS = 0.24
GAZE_BLEND_RATE = 8.0
MAX_DT = 0.1

__all__ = ["EyeEmotionEngine", "compose_eye_expression"]


class EyeEmotionEngine:
    """Drives multi-emotion eye animations, organic blinking, sleep, and live reactions."""

    def __init__(
        self,
        seed: int | None = None,
        *,
        sleep: EyeSleep | None = None,
    ) -> None:
        self._rng = random.Random(seed)
        self._sleep = sleep if sleep is not None else EyeSleep()
        self._blinker = OrganicBlinker(self._rng)
        self._voice = VoiceMotion()
        self._state = "idle"
        self._now = 0.0
        self.reset()

    @property
    def state(self) -> str:
        return self._state

    @property
    def sleepiness(self) -> float:
        return self._sleep.sleepiness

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
        expr = self._raw_expression()
        return self._voice.apply(expr, self._state, self._blinker.multiplier())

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
        self._sleep.reset()
        self._blinker.reset(self._now)
        self._voice.reset()
        if self._state != "idle":
            self._pick_stance(self._state)

    def set_state(self, new_state: str) -> None:
        if new_state == self._state:
            return
        prev_expr = self._raw_expression()
        prev_state = self._state
        self._state = new_state
        self._sleep.reset()
        self._voice.clear_state_targets(new_state)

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
        self._sleep.poke()
        emotion_name = EVENT_REACTIONS.get(event_name)
        emotion = EMOTIONS.get(emotion_name) if emotion_name else None
        if emotion is None:
            return
        self._start_blend(self._raw_expression())
        self._reaction = emotion
        self._reaction_t = 0.0

    def interrupt_idle(self) -> None:
        """Wake from sleep or yield any idle reaction smoothly on user interaction."""
        if self._state != "idle":
            return
        was_resting = not self._sleep.is_awake
        self._sleep.poke()
        if was_resting:
            min_next = self._now + self._rng.uniform(IDLE_MIN_GAP, IDLE_MAX_GAP)
            if self._next_idle_at < min_next:
                self._next_idle_at = min_next
        if self._reaction is None:
            return
        self._start_blend(self._raw_expression(), duration=INTERRUPT_BLEND_SECONDS)
        self._reaction = None
        self._reaction_t = 0.0
        self._next_idle_at = self._now + self._rng.uniform(IDLE_MIN_GAP, IDLE_MAX_GAP)

    def on_speech_chunk(self, seconds: float = 0.5) -> None:
        """Kick a subtle lively phrase accent on a new spoken chunk."""
        self._voice.on_speech_chunk(self._state, seconds)

    def set_mic_level(self, level: float) -> None:
        """Update live microphone loudness 0..1 (used while listening)."""
        self._voice.set_mic_level(level)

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

        self._sleep.tick(
            dt,
            active=(self._state == "idle"),
            reset_quiet=(gaze_active or music_active or expanded),
        )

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

        awake = self._sleep.is_awake
        can_idle = (
            self._state == "idle"
            and self._reaction is None
            and awake
            and not gaze_active
            and not music_active
            and not expanded
        )
        if can_idle and now >= self._next_idle_at:
            pool = STATE_POOLS.get("idle", ())
            if pool:
                name = pick_weighted(self._rng, pool, self._last_idle_name)
                self._last_idle_name = name
                self._start_blend(self._raw_expression())
                self._reaction = EMOTIONS[name]
                self._reaction_t = 0.0
        elif not can_idle and self._state == "idle" and self._reaction is None:
            min_next = now + 1.8
            if self._next_idle_at < min_next:
                self._next_idle_at = min_next

        target_ag = self._target_allow_gaze()
        self._gaze_weight += (target_ag - self._gaze_weight) * blend_factor(
            dt, GAZE_BLEND_RATE
        )
        if abs(target_ag - self._gaze_weight) < 1e-3:
            self._gaze_weight = target_ag

        allow_blink = awake and self._state not in NO_BLINK_STATES
        if self._reaction is not None and not self._reaction.allow_blink:
            allow_blink = False
        elif self._stance is not None and not self._stance.allow_blink:
            allow_blink = False
        self._blinker.tick(dt, now, allow=allow_blink)
        self._voice.tick(dt, self._state)

    def _pick_stance(self, state: str) -> None:
        pool = STATE_POOLS.get(state, ())
        if not pool:
            self._stance = None
            return
        name = pick_weighted(self._rng, pool, self._last_stance_name)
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

        if self._state == "idle":
            target = self._sleep.apply(target)

        if self._blend_from is not None and self._blend_k < 1.0:
            return blend_eye_expression(
                self._blend_from, target, smoothstep(self._blend_k)
            )
        return target
