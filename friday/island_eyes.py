"""Coordinate the island's gaze, music response and facial expression."""
from __future__ import annotations

from friday.eye_emotions import EyeEmotionEngine, compose_eye_expression
from friday.eye_gaze import EyeGaze
from friday.eye_geometry import EyeExpression
from friday.eye_groove import EyeGroove, GroovePose
from friday.eye_sleep import EyeSleep
from friday.music_spectrum import SpectrumFrame


class IslandEyes:
    def __init__(self, groove: EyeGroove, seed: int | None, sleep: EyeSleep | None) -> None:
        self._groove = groove
        self.emotions = EyeEmotionEngine(seed=seed, sleep=sleep)
        self.gaze = EyeGaze()
        self._cached: EyeExpression | None = None

    def invalidate(self) -> None:
        self._cached = None

    def reset(self, state: str) -> None:
        self.gaze.reset()
        self._groove.reset()
        self.emotions.reset()
        self.emotions.set_state(state)
        self.invalidate()

    def tick(
        self,
        dt: float,
        now: float,
        spectrum: SpectrumFrame,
        *,
        can_gaze: bool,
        can_groove: bool,
        music_playing: bool,
        lyrics_active: bool,
        expanded: bool,
    ) -> None:
        self.invalidate()
        previous_move = self.gaze.move_count
        self.gaze.tick(dt, now, active=can_gaze)
        if can_gaze and self.gaze.move_count != previous_move:
            self.emotions.interrupt_idle()
        self._groove.tick(dt, spectrum, active=can_groove)
        gx, gy = self.gaze.offset
        self.emotions.tick(
            dt,
            now,
            gaze_active=can_gaze and (abs(gx) > 0.02 or abs(gy) > 0.02),
            music_active=lyrics_active or (
                can_groove and (music_playing or self._groove.blend > 0.05)
            ),
            expanded=expanded,
        )

    def expression(self, state: str, pulse: float, mute_k: float) -> EyeExpression:
        if self._cached is not None:
            return self._cached
        groove = self._groove.pose if state == "idle" else GroovePose()
        expr = compose_eye_expression(
            self.emotions.expression,
            state,
            pulse,
            self.gaze.offset,
            groove,
            allow_gaze=self.emotions.allow_gaze,
        )
        if mute_k > 0.0:
            w_scale = 1.0 + 0.14 * mute_k
            top_min = 0.68 * mute_k
            bot_min = 0.12 * mute_k
            expr = expr._replace(
                left=expr.left._replace(
                    w_mul=expr.left.w_mul * w_scale,
                    top_lid=max(expr.left.top_lid, top_min),
                    bottom_lid=max(expr.left.bottom_lid, bot_min),
                ),
                right=expr.right._replace(
                    w_mul=expr.right.w_mul * w_scale,
                    top_lid=max(expr.right.top_lid, top_min),
                    bottom_lid=max(expr.right.bottom_lid, bot_min),
                ),
                dy=expr.dy + 0.6 * mute_k,
            )
        self._cached = expr
        return expr
