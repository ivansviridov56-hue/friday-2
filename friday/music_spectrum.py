"""Pure-math frequency spectrum analyzer for PCM audio (no audio drivers or threads)."""

from __future__ import annotations

import math
from typing import NamedTuple

import numpy as np

SILENCE_RMS = 1e-4
NO_DATA_HOLD = 0.08  # seconds without loud audio before decay begins
SILENCE_HOLD = 0.25  # seconds of quiet before `active` turns False
ATTACK_RATE = 28.0
DECAY_RATE = 9.0
PEAK_ATTACK = 14.0
PEAK_DECAY = 0.45
MIN_PEAK = 0.65
LOG_GAIN = 8.0
NOISE_FLOOR = 0.03
MAX_DT = 0.1


class SpectrumFrame(NamedTuple):
    bands: tuple[float, ...]
    bass: float
    energy: float
    treble: float
    active: bool


def _band_slices(
    sample_rate: int,
    fft_size: int,
    num_bands: int,
    min_freq: float,
    max_freq: float,
) -> list[tuple[int, int]]:
    freqs = np.fft.rfftfreq(fft_size, 1.0 / sample_rate)
    max_bin = len(freqs) - 1
    edges = np.geomspace(min_freq, max_freq, num_bands + 1)
    slices: list[tuple[int, int]] = []
    for k in range(num_bands):
        lo = int(np.searchsorted(freqs, edges[k], side="left"))
        hi = int(np.searchsorted(freqs, edges[k + 1], side="left"))
        lo = min(max(lo, 1), max_bin)
        hi = max(lo + 1, min(hi, len(freqs)))
        slices.append((lo, hi))
    return slices


class MusicSpectrum:
    """Computes smoothed logarithmic frequency bands from float32 stereo/mono PCM."""

    def __init__(
        self,
        sample_rate: int = 48000,
        channels: int = 2,
        num_bands: int = 10,
        fft_size: int = 2048,
    ) -> None:
        if sample_rate <= 0 or channels < 1 or num_bands < 2 or fft_size < 256:
            raise ValueError("invalid spectrum parameters")
        self._channels = channels
        self._num_bands = num_bands
        self._fft_size = fft_size
        self._window = np.hanning(fft_size).astype(np.float32)
        self._norm = 2.0 / float(np.sum(self._window))
        top_freq = min(12000.0, sample_rate * 0.45)
        low_freq = min(45.0, top_freq * 0.1)
        self._slices = _band_slices(
            sample_rate, fft_size, num_bands, low_freq, top_freq
        )
        centers = np.geomspace(low_freq, top_freq, num_bands)
        self._tilt = np.clip((centers / 400.0) ** 0.15, 0.75, 1.55)
        self._buf = np.zeros(fft_size, dtype=np.float32)
        self._targets = np.zeros(num_bands, dtype=np.float64)
        self._bands = np.zeros(num_bands, dtype=np.float64)
        self._peak = MIN_PEAK
        self._since_loud = SILENCE_HOLD
        self._dirty = False

    def feed(self, pcm: bytes) -> None:
        """Append interleaved little-endian float32 PCM bytes."""
        frame_bytes = 4 * self._channels
        usable = len(pcm) - (len(pcm) % frame_bytes)
        if usable <= 0:
            return
        arr = np.frombuffer(pcm, dtype="<f4", count=usable // 4)
        if self._channels > 1:
            arr = arr.reshape(-1, self._channels).mean(axis=1)
        self.feed_mono(arr)

    def feed_mono(self, samples: np.ndarray) -> None:
        """Append mono float32 samples into the sliding analysis window."""
        arr = np.asarray(samples, dtype=np.float32).ravel()
        if arr.size == 0:
            return
        np.nan_to_num(arr, nan=0.0, posinf=0.0, neginf=0.0, copy=False)
        rms = float(np.sqrt(np.mean(arr * arr)))
        if arr.size >= self._fft_size:
            self._buf[:] = arr[-self._fft_size :]
        else:
            keep = self._fft_size - arr.size
            self._buf[:keep] = self._buf[arr.size :]
            self._buf[keep:] = arr
        if rms >= SILENCE_RMS:
            self._since_loud = 0.0
            self._dirty = True

    def step(self, dt: float) -> SpectrumFrame:
        """Advance smoothing by `dt` seconds and return the current spectrum frame."""
        dt = min(max(float(dt), 0.0), MAX_DT)
        self._since_loud += dt
        if self._since_loud <= NO_DATA_HOLD:
            if self._dirty:
                self._update_targets(dt)
                self._dirty = False
        else:
            self._targets.fill(0.0)
            decay = 1.0 - math.exp(-PEAK_DECAY * dt)
            self._peak = max(MIN_PEAK, self._peak + (MIN_PEAK - self._peak) * decay)

        if dt > 0.0:
            rise = 1.0 - math.exp(-ATTACK_RATE * dt)
            fall = 1.0 - math.exp(-DECAY_RATE * dt)
            for i in range(self._num_bands):
                k = rise if self._targets[i] > self._bands[i] else fall
                self._bands[i] += (self._targets[i] - self._bands[i]) * k

        bands = tuple(float(v) for v in self._bands)
        bass_n = max(1, self._num_bands // 4)
        treble_start = max(1, self._num_bands - max(1, self._num_bands // 3))
        bass = (
            float(max(self._bands[:bass_n])) * 0.5
            + float(np.mean(self._bands[:bass_n])) * 0.5
        )
        energy = float(np.mean(self._bands))
        treble = float(np.mean(self._bands[treble_start:]))
        active = self._since_loud < SILENCE_HOLD or float(self._bands.max()) > 0.02
        return SpectrumFrame(
            bands=bands, bass=bass, energy=energy, treble=treble, active=active
        )

    def _update_targets(self, dt: float) -> None:
        mag = np.abs(np.fft.rfft(self._buf * self._window)) * self._norm
        raw = np.array(
            [math.sqrt(float(np.sum(mag[lo:hi] ** 2))) for lo, hi in self._slices],
            dtype=np.float64,
        )
        raw *= self._tilt
        compressed = np.maximum(0.0, np.log1p(LOG_GAIN * raw) - NOISE_FLOOR)
        cur_max = float(compressed.max())
        rate = PEAK_ATTACK if cur_max > self._peak else PEAK_DECAY
        factor = 1.0 - math.exp(-rate * max(dt, 0.02))
        self._peak = max(
            MIN_PEAK, self._peak + (max(cur_max, MIN_PEAK) - self._peak) * factor
        )
        self._targets = np.clip(compressed / self._peak, 0.0, 1.0)
