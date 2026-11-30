"""Music-driven groove animation for the island eyes: pure logic, no Qt.

Turns smoothed SpectrumFrame values into gentle, beat-coupled swaying, nodding,
head tilt and selectable bass effects while the eyes are idle and collapsed.
"""

from __future__ import annotations

import math
from typing import NamedTuple

from friday.island_logic import blend_factor
from friday.music_spectrum import SpectrumFrame

EYE_MUSIC_CHOICES: tuple[str, ...] = ("off", "on")
DEFAULT_EYE_MUSIC = "off"

EYE_BASS_CHOICES: tuple[str, ...] = ("off", "pulse", "wink", "spring", "drop")
DEFAULT_EYE_BASS = "off"

BLEND_IN_RATE = 6.0  # 1/s, smooth fade-in when music starts
BLEND_OUT_RATE = 5.5  # 1/s, calms down smoothly in ~0.5 s on pause
BLEND_SNAP = 0.002

ENERGY_RATE = 6.0  # 1/s
ENERGY_GAIN = 2.0  # real songs average ~0.25..0.5 across all 10 bands
BASS_SLOW_RATE = 1.8  # 1/s, moving baseline for beat onset detection
TREBLE_SLOW_RATE = 2.5  # 1/s, moving baseline for snare/hi-hat pops
KICK_ATTACK = 45.0  # 1/s
KICK_DECAY = 10.0  # 1/s
SPARK_ATTACK = 38.0  # 1/s
SPARK_DECAY = 11.0  # 1/s
ONSET_GAIN = 5.5
TREBLE_GAIN = 3.2
HIGH_BASS_THRESHOLD = 0.50
HIGH_BASS_GAIN = 0.55

BASE_SWAY_SPEED = 4.2  # rad/s
ENERGY_SWAY_SPEED = 2.6  # rad/s
KICK_SWAY_BOOST = 3.0  # rad/s
SWAY_SHAPE = 1.35  # tanh shaping: crisper transitions across the middle

SWAY_BASE_X = 2.0  # px
SWAY_ENERGY_X = 2.8  # px
ARC_BASE_Y = 0.7  # px
ARC_ENERGY_Y = 0.8  # px
ARC_UP_BIAS = 0.7  # px upward bias so bouncy nods stay clear of the bottom edge
KICK_NOD_Y = 1.9  # px, crisp downward nod on bass kick
SPARK_LIFT_Y = 0.8  # px, light upward perk on snare/treble pops
TILT_BASE_DEG = 6.0  # degrees
TILT_ENERGY_DEG = 7.5  # degrees
TREBLE_STRETCH = 0.35  # negative squash on treble hits between kicks

SQUASH_W = 0.22
SQUASH_H = 0.18
BEAT_COOLDOWN = 0.24
BEAT_TRIGGER_ONSET = 0.12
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
    """Return `name` if it is a known eye-music choice, otherwise DEFAULT_EYE_MUSIC."""
    if isinstance(name, str) and name in EYE_MUSIC_CHOICES:
        return name
    return DEFAULT_EYE_MUSIC


def eye_bass_or_default(name: str | None) -> str:
    """Return `name` if it is a known bass effect, otherwise DEFAULT_EYE_BASS."""
    if isinstance(name, str) and name in EYE_BASS_CHOICES:
        return name
    return DEFAULT_EYE_BASS


class EyeGroove:
    """Tracks beat transients and energy to produce smooth eye groove motion."""

    def __init__(self, mode: str = DEFAULT_EYE_BASS) -> None:
        self._mode = eye_bass_or_default(mode)
        self._blend = 0.0
        self._phase = 0.0
        self._energy = 0.0
        self._bass_slow = 0.0
        self._treble_slow = 0.0
        self._bass_drop = 0.0
        self._kick = 0.0
        self._spark = 0.0
        self._prev_onset = 0.0
        self._since_beat = BEAT_COOLDOWN
        self._spring_y = 0.0
        self._spring_vy = 0.0

    @property
    def blend(self) -> float:
        return self._blend

    @property
    def mode(self) -> str:
        return self._mode

    def set_mode(self, mode: str) -> None:
        self._mode = eye_bass_or_default(mode)

    @property
    def pose(self) -> GroovePose:
        b = self._blend
        if b <= 0.0:
            return GroovePose()
        sin_p = math.sin(self._phase)
        shaped = math.tanh(SWAY_SHAPE * sin_p) / math.tanh(SWAY_SHAPE)
        step_bounce = -math.cos(2.0 * self._phase)
        amp_x = (SWAY_BASE_X + SWAY_ENERGY_X * self._energy) * b
        amp_arc_y = (ARC_BASE_Y + ARC_ENERGY_Y * self._energy) * b
        max_angle = (TILT_BASE_DEG + TILT_ENERGY_DEG * self._energy) * b
        squash = (self._kick - TREBLE_STRETCH * self._spark * (1.0 - self._kick)) * b

        dx = amp_x * shaped
        dy = (
            amp_arc_y * step_bounce
            - ARC_UP_BIAS * b
            + KICK_NOD_Y * self._kick * b
            - SPARK_LIFT_Y * self._spark * b
        )
        angle = max_angle * shaped
        wl = wr = 1.0 + SQUASH_W * squash
        hl = hr = 1.0 - SQUASH_H * squash
        flash = 0.0

        if self._mode == "pulse":
            pulse = self._kick * b
            wl = wr = 1.0 + 0.34 * pulse
            hl = hr = 1.0 + 0.18 * pulse
            flash = 0.42 * pulse
        elif self._mode == "wink":
            accent = (0.35 + 0.65 * self._kick) * b
            left_wink = max(0.0, -shaped) * accent
            right_wink = max(0.0, shaped) * accent
            hl = (1.0 - 0.14 * squash) * (1.0 - 0.30 * left_wink + 0.06 * right_wink)
            hr = (1.0 - 0.14 * squash) * (1.0 - 0.30 * right_wink + 0.06 * left_wink)
            wl = 1.0 + 0.18 * squash + 0.12 * left_wink
            wr = 1.0 + 0.18 * squash + 0.12 * right_wink
        elif self._mode == "spring":
            dy = (
                amp_arc_y * step_bounce
                - ARC_UP_BIAS * b
                + self._spring_y * b
                - SPARK_LIFT_Y * self._spark * b
            )
        elif self._mode == "drop":
            vibe = min(max((self._bass_drop - 0.25) / 0.42, 0.0), 1.0) * b
            wl = wr = 1.0 + 0.24 * vibe + 0.16 * max(0.0, squash)
            hl = hr = (1.0 - 0.34 * vibe) * (1.0 - 0.14 * squash)

        return GroovePose(
            dx=dx,
            dy=dy,
            angle=angle,
            w_mul_l=wl,
            h_mul_l=hl,
            w_mul_r=wr,
            h_mul_r=hr,
            flash=flash,
        )

    def reset(self) -> None:
        """Immediately calm all groove motion back to neutral."""
        self._blend = 0.0
        self._phase = 0.0
        self._energy = 0.0
        self._bass_slow = 0.0
        self._treble_slow = 0.0
        self._bass_drop = 0.0
        self._kick = 0.0
        self._spark = 0.0
        self._prev_onset = 0.0
        self._since_beat = BEAT_COOLDOWN
        self._spring_y = 0.0
        self._spring_vy = 0.0

    def tick(self, dt: float, spectrum: SpectrumFrame, active: bool = True) -> None:
        if dt <= 0.0:
            return
        dt = min(dt, MAX_DT)
        want = active and spectrum.active

        target_blend = 1.0 if want else 0.0
        blend_rate = BLEND_IN_RATE if want else BLEND_OUT_RATE
        self._blend += (target_blend - self._blend) * blend_factor(dt, blend_rate)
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
        if (
            want
            and onset >= BEAT_TRIGGER_ONSET
            and onset > self._prev_onset
            and self._since_beat >= BEAT_COOLDOWN
        ):
            self._since_beat = 0.0
            self._spring_vy += SPRING_IMPULSE * min(1.3, 0.65 + onset * 2.0)
        self._prev_onset = onset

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
