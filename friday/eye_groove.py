"""Music-driven groove and beat-dance animation for the island eyes: pure logic, no Qt.

Supports five eye-music styles (`off`, `groove`, `nod`, `sway`, `bounce`) combined
with five bass effects (`off`, `pulse`, `wink`, `spring`, `drop`) while idle and
collapsed. Everything eases smoothly in and out over ~0.5 s on pause.
"""

from __future__ import annotations

import math
from typing import NamedTuple

from friday.island_logic import blend_factor
from friday.music_spectrum import SpectrumFrame
from friday.transparency import parse_percent

EYE_MUSIC_CHOICES: tuple[str, ...] = ("off", "groove", "nod", "sway", "bounce")
DEFAULT_EYE_MUSIC = "off"

EYE_BASS_CHOICES: tuple[str, ...] = ("off", "pulse", "wink", "spring", "drop")
DEFAULT_EYE_BASS = "off"

DEFAULT_EYE_SENSITIVITY = 50
MIN_EYE_HEIGHT_MUL = 0.25

BLEND_IN_RATE = 6.0  # 1/s, smooth fade-in when music starts
BLEND_OUT_RATE = 5.5  # 1/s, calms down smoothly in ~0.5 s on pause
BLEND_SNAP = 0.002

# Continuous groove & beat-transient parameters (from try-b)
ENERGY_RATE = 6.0
ENERGY_GAIN = 2.0
BASS_SLOW_RATE = 1.8
TREBLE_SLOW_RATE = 2.5
KICK_ATTACK = 45.0
KICK_DECAY = 10.0
SPARK_ATTACK = 38.0
SPARK_DECAY = 11.0
ONSET_GAIN = 5.5
TREBLE_GAIN = 3.2
HIGH_BASS_THRESHOLD = 0.50
HIGH_BASS_GAIN = 0.55

BASE_SWAY_SPEED = 4.2
ENERGY_SWAY_SPEED = 2.6
KICK_SWAY_BOOST = 3.0
SWAY_SHAPE = 1.35

SWAY_BASE_X = 2.0
SWAY_ENERGY_X = 2.8
ARC_BASE_Y = 0.7
ARC_ENERGY_Y = 0.8
ARC_UP_BIAS = 0.7
KICK_NOD_Y = 1.9
SPARK_LIFT_Y = 0.8
TILT_BASE_DEG = 6.0
TILT_ENERGY_DEG = 7.5
TREBLE_STRETCH = 0.35
SQUASH_W = 0.22
SQUASH_H = 0.18

# Discrete beat-dance parameters (ported from try-a)
NOD_PX = 2.5
SWAY_PX = 2.5
BOUNCE_SQUASH = 0.18
BEAT_DECAY_SECONDS = 0.18
SWAY_EASE_SECONDS = 0.12
AVG_SECONDS = 0.3
BEAT_RISE = 0.08
BEAT_MIN_BASS = 0.15
BEAT_GAP_SECONDS = 0.25

# Damped spring parameters for `spring` bass effect
SPRING_STIFFNESS = 340.0
SPRING_DAMPING = 16.0
SPRING_IMPULSE = 64.0

MAX_DT = 0.1


class GroovePose(NamedTuple):
    dx: float = 0.0
    dy: float = 0.0
    angle: float = 0.0
    w_mul_l: float = 1.0
    h_mul_l: float = 1.0
    w_mul_r: float = 1.0
    h_mul_r: float = 1.0
    flash: float = 0.0


def eye_music_or_default(name: str | None) -> str:
    """Return `name` if it is a known eye-music style, otherwise DEFAULT_EYE_MUSIC."""
    if isinstance(name, str) and name in EYE_MUSIC_CHOICES:
        return name
    return DEFAULT_EYE_MUSIC


def eye_bass_or_default(name: str | None) -> str:
    """Return `name` if it is a known bass effect, otherwise DEFAULT_EYE_BASS."""
    if isinstance(name, str) and name in EYE_BASS_CHOICES:
        return name
    return DEFAULT_EYE_BASS


def sensitivity_or_default(
    value: object, default: int = DEFAULT_EYE_SENSITIVITY
) -> int:
    """Return a valid 0..100 sensitivity percent, otherwise `default`."""
    parsed = parse_percent(value)
    return parsed if parsed is not None else default


def sensitivity_scale(percent: int) -> float:
    """Map 0..100 sensitivity percent to amplitude scale (0 -> 0.0, 50 -> 1.0, 100 -> 2.0)."""
    return min(max(int(percent), 0), 100) / 50.0


def _follow(value: float, target: float, dt: float, seconds: float) -> float:
    if dt <= 0.0:
        return value
    return value + (target - value) * (1.0 - math.exp(-dt / seconds))


class EyeGroove:
    """Combines selectable dance styles and bass effects for the island eyes."""

    def __init__(
        self,
        style: str = DEFAULT_EYE_MUSIC,
        mode: str = DEFAULT_EYE_BASS,
        sensitivity: int = DEFAULT_EYE_SENSITIVITY,
    ) -> None:
        self._style = eye_music_or_default(style)
        self._shown_style = self._style if self._style != "off" else "groove"
        self._mode = eye_bass_or_default(mode)
        self._sensitivity = sensitivity_or_default(sensitivity, DEFAULT_EYE_SENSITIVITY)
        self.reset()

    @property
    def blend(self) -> float:
        return self._blend

    @property
    def style(self) -> str:
        return self._style

    @property
    def mode(self) -> str:
        return self._mode

    def set_style(self, style: str | None) -> None:
        self._style = eye_music_or_default(style)
        if self._style != "off":
            self._shown_style = self._style

    def set_mode(self, mode: str | None) -> None:
        self._mode = eye_bass_or_default(mode)

    @property
    def sensitivity(self) -> int:
        return self._sensitivity

    def set_sensitivity(self, percent: object) -> None:
        self._sensitivity = sensitivity_or_default(percent, DEFAULT_EYE_SENSITIVITY)

    @property
    def pose(self) -> GroovePose:
        b = self._blend
        s = sensitivity_scale(self._sensitivity)
        if b <= 0.0 or s <= 0.0:
            return GroovePose()

        sin_p = math.sin(self._phase)
        shaped = math.tanh(SWAY_SHAPE * sin_p) / math.tanh(SWAY_SHAPE)
        step_bounce = -math.cos(2.0 * self._phase)
        amp_x = (SWAY_BASE_X + SWAY_ENERGY_X * self._energy) * b
        amp_arc_y = (ARC_BASE_Y + ARC_ENERGY_Y * self._energy) * b
        max_angle = (TILT_BASE_DEG + TILT_ENERGY_DEG * self._energy) * b
        squash = (self._kick - TREBLE_STRETCH * self._spark * (1.0 - self._kick)) * b

        if self._shown_style == "nod":
            dx, dy, angle = 0.0, NOD_PX * self._beat_env * b, 0.0
            lateral = self._beat_sway
            wl = wr = hl = hr = 1.0
        elif self._shown_style == "sway":
            dx, dy, angle = SWAY_PX * self._beat_sway * b, 0.0, 0.0
            lateral = self._beat_sway
            wl = wr = hl = hr = 1.0
        elif self._shown_style == "bounce":
            dx, dy, angle = 0.0, NOD_PX * self._beat_env * b, 0.0
            lateral = self._beat_sway
            sq = BOUNCE_SQUASH * self._beat_env * b
            wl = wr = 1.0 + 0.5 * sq
            hl = hr = 1.0 - sq
        else:
            dx = amp_x * shaped
            dy = (
                amp_arc_y * step_bounce
                - ARC_UP_BIAS * b
                + KICK_NOD_Y * self._kick * b
                - SPARK_LIFT_Y * self._spark * b
            )
            angle = max_angle * shaped
            lateral = shaped
            wl = wr = 1.0 + SQUASH_W * squash
            hl = hr = 1.0 - SQUASH_H * squash

        flash = 0.0
        if self._mode == "pulse":
            pulse = self._kick * b
            wl = wr = max(wl, 1.0 + 0.34 * pulse)
            hl = hr = max(hl, 1.0 + 0.18 * pulse)
            flash = 0.42 * pulse
        elif self._mode == "wink":
            accent = (0.35 + 0.65 * self._kick) * b
            left_wink = max(0.0, -lateral) * accent
            right_wink = max(0.0, lateral) * accent
            hl *= 1.0 - 0.30 * left_wink + 0.06 * right_wink
            hr *= 1.0 - 0.30 * right_wink + 0.06 * left_wink
            wl += 0.12 * left_wink
            wr += 0.12 * right_wink
        elif self._mode == "spring":
            if self._shown_style == "groove":
                dy = (
                    amp_arc_y * step_bounce
                    - ARC_UP_BIAS * b
                    + self._spring_y * b
                    - SPARK_LIFT_Y * self._spark * b
                )
            else:
                dy = self._spring_y * b
        elif self._mode == "drop":
            vibe = min(max((self._bass_drop - 0.25) / 0.42, 0.0), 1.0) * b
            wl *= 1.0 + 0.24 * vibe
            wr *= 1.0 + 0.24 * vibe
            hl *= 1.0 - 0.34 * vibe
            hr *= 1.0 - 0.34 * vibe

        base = GroovePose(
            dx=dx,
            dy=dy,
            angle=angle,
            w_mul_l=wl,
            h_mul_l=hl,
            w_mul_r=wr,
            h_mul_r=hr,
            flash=flash,
        )
        if s == 1.0:
            return base
        return GroovePose(
            dx=base.dx * s,
            dy=base.dy * s,
            angle=base.angle * s,
            w_mul_l=1.0 + (base.w_mul_l - 1.0) * s,
            h_mul_l=max(MIN_EYE_HEIGHT_MUL, 1.0 + (base.h_mul_l - 1.0) * s),
            w_mul_r=1.0 + (base.w_mul_r - 1.0) * s,
            h_mul_r=max(MIN_EYE_HEIGHT_MUL, 1.0 + (base.h_mul_r - 1.0) * s),
            flash=min(1.0, base.flash * s),
        )

    def reset(self) -> None:
        """Immediately calm all motion back to neutral (keeps selected style and mode)."""
        self._blend = 0.0
        self._phase = 0.0
        self._energy = 0.0
        self._bass_slow = 0.0
        self._treble_slow = 0.0
        self._bass_drop = 0.0
        self._kick = 0.0
        self._spark = 0.0
        self._avg = 0.0
        self._beat_env = 0.0
        self._since_beat = BEAT_GAP_SECONDS
        self._beat_side = 1.0
        self._beat_sway = 0.0
        self._spring_y = 0.0
        self._spring_vy = 0.0

    def tick(self, dt: float, spectrum: SpectrumFrame, active: bool = True) -> None:
        if dt <= 0.0:
            return
        dt = min(dt, MAX_DT)
        want = active and self._style != "off" and spectrum.active

        blend_rate = BLEND_IN_RATE if want else BLEND_OUT_RATE
        self._blend += ((1.0 if want else 0.0) - self._blend) * blend_factor(
            dt, blend_rate
        )
        if not want and self._blend < BLEND_SNAP:
            self._blend = 0.0

        bass = min(max(spectrum.bass, 0.0), 1.0) if want else 0.0
        treble = min(max(spectrum.treble, 0.0), 1.0) if want else 0.0
        raw_energy = min(max(spectrum.energy, 0.0), 1.0) if want else 0.0
        energy = min(1.0, raw_energy * ENERGY_GAIN)

        self._energy += (energy - self._energy) * blend_factor(dt, ENERGY_RATE)
        self._bass_slow += (bass - self._bass_slow) * blend_factor(dt, BASS_SLOW_RATE)
        self._treble_slow += (treble - self._treble_slow) * blend_factor(
            dt, TREBLE_SLOW_RATE
        )
        drop_rate = 2.2 if bass > self._bass_drop else 1.2
        self._bass_drop += (bass - self._bass_drop) * blend_factor(dt, drop_rate)

        onset = max(0.0, bass - self._bass_slow) if want else 0.0
        if want:
            raw_kick = min(
                1.0,
                onset * ONSET_GAIN
                + max(0.0, bass - HIGH_BASS_THRESHOLD) * HIGH_BASS_GAIN,
            )
            raw_spark = min(1.0, max(0.0, treble - self._treble_slow) * TREBLE_GAIN)
        else:
            raw_kick = 0.0
            raw_spark = 0.0
        kick_rate = KICK_ATTACK if raw_kick > self._kick else KICK_DECAY
        spark_rate = SPARK_ATTACK if raw_spark > self._spark else SPARK_DECAY
        self._kick += (raw_kick - self._kick) * blend_factor(dt, kick_rate)
        self._spark += (raw_spark - self._spark) * blend_factor(dt, spark_rate)

        self._since_beat += dt
        rise = bass - self._avg
        is_beat = (
            want
            and bass > BEAT_MIN_BASS
            and rise > BEAT_RISE
            and self._since_beat >= BEAT_GAP_SECONDS
        )
        if is_beat:
            self._beat_env = 1.0
            self._since_beat = 0.0
            self._beat_side = -self._beat_side
            self._spring_vy += SPRING_IMPULSE * min(1.3, 0.65 + rise * 2.0)
        else:
            self._beat_env *= math.exp(-dt / BEAT_DECAY_SECONDS)
        self._avg = _follow(self._avg, bass, dt, AVG_SECONDS)
        self._beat_sway = _follow(
            self._beat_sway, self._beat_side, dt, SWAY_EASE_SECONDS
        )

        acc = -SPRING_STIFFNESS * self._spring_y - SPRING_DAMPING * self._spring_vy
        self._spring_vy += acc * dt
        self._spring_y = min(max(self._spring_y + self._spring_vy * dt, -2.4), 3.4)

        if self._blend > 0.0:
            speed = (
                BASE_SWAY_SPEED
                + ENERGY_SWAY_SPEED * self._energy
                + KICK_SWAY_BOOST * self._kick
            )
            if not want:
                speed *= self._blend
            self._phase = (self._phase + dt * speed) % (2.0 * math.pi)
        elif not want:
            self._phase = 0.0
