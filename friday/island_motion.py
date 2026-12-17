"""Wave and equalizer motion, advanced once per island frame."""
from __future__ import annotations

from friday.island_edges import (
    EQ_PHASE_BASE,
    EQ_PHASE_ENERGY,
    ease_blend,
    ease_spectrum,
    pulse_wave,
    should_show_music,
)
from friday.island_logic import WAVE_EASE_RATE, blend_factor, ease_params, wave_params
from friday.music_spectrum import SpectrumFrame

_SILENCE = SpectrumFrame((0.0,) * 10, 0.0, 0.0, 0.0, False)


class IslandMotion:
    def __init__(self) -> None:
        self.wave = wave_params("idle")
        self.phase = 0.0
        self.eq_phase = 0.0
        self.eq_blend = 0.0
        self.spectrum = _SILENCE
        self.target = _SILENCE
        self.silent = False

    def tick(self, dt: float, state: str, edge: str, expand: float) -> None:
        """Smooth changed inputs while advancing both clocks even in silence."""
        wave = wave_params(state)
        if self.wave != wave:
            self.wave = ease_params(self.wave, wave, blend_factor(dt, WAVE_EASE_RATE))
        target = _SILENCE if self.silent else self.target
        if self.spectrum != target:
            self.spectrum = ease_spectrum(self.spectrum, target, dt)
        want_eq = should_show_music(edge, state, expand, target.active)
        self.eq_blend = ease_blend(self.eq_blend, want_eq, dt)
        speed = self.wave.speed
        if edge == "pulse" and self.eq_blend > 0.0:
            _, _, beat_speed = pulse_wave(
                self.wave.amplitude,
                self.wave.spatial,
                self.spectrum.bass,
                self.spectrum.energy,
                self.spectrum.treble,
                self.eq_blend,
            )
            speed += (beat_speed - speed) * self.eq_blend
        self.phase += dt * speed
        self.eq_phase += dt * (EQ_PHASE_BASE + EQ_PHASE_ENERGY * self.spectrum.energy)
