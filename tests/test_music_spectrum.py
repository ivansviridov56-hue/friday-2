import math

import numpy as np
import pytest

from friday.music_spectrum import MusicSpectrum


def _stereo_pcm(
    freq: float, amp: float, seconds: float = 0.08, rate: int = 48000
) -> bytes:
    n = int(rate * seconds)
    t = np.arange(n, dtype=np.float32) / rate
    mono = amp * np.sin(2.0 * math.pi * freq * t)
    stereo = np.column_stack([mono, mono]).astype("<f4")
    return stereo.tobytes()


def test_invalid_params_raise() -> None:
    with pytest.raises(ValueError):
        MusicSpectrum(sample_rate=0)
    with pytest.raises(ValueError):
        MusicSpectrum(channels=0)
    with pytest.raises(ValueError):
        MusicSpectrum(num_bands=1)
    with pytest.raises(ValueError):
        MusicSpectrum(fft_size=64)


def test_silence_stays_zero_and_inactive() -> None:
    spec = MusicSpectrum()
    spec.feed(_stereo_pcm(100.0, 0.0))
    frame = spec.step(0.02)
    assert frame.active is False
    assert frame.energy == 0.0
    assert all(b == 0.0 for b in frame.bands)


def test_low_frequency_lights_bass_more_than_treble() -> None:
    spec = MusicSpectrum()
    chunk = _stereo_pcm(65.0, 0.35, seconds=0.06)
    for _ in range(5):
        spec.feed(chunk)
        frame = spec.step(0.02)
    assert frame.active is True
    assert frame.bass > 0.4
    assert frame.bass > frame.treble * 3.0


def test_high_frequency_lights_treble_more_than_bass() -> None:
    spec = MusicSpectrum()
    chunk = _stereo_pcm(4500.0, 0.35, seconds=0.06)
    for _ in range(5):
        spec.feed(chunk)
        frame = spec.step(0.02)
    assert frame.active is True
    assert frame.treble > 0.3
    assert frame.treble > frame.bass * 3.0


def test_pause_without_new_frames_decays_to_inactive() -> None:
    spec = MusicSpectrum()
    spec.feed(_stereo_pcm(80.0, 0.4, seconds=0.06))
    assert spec.step(0.02).active is True
    for _ in range(15):
        frame = spec.step(0.05)
    assert frame.active is False
    assert frame.energy < 0.02


def test_quiet_track_is_still_visible_without_clipping() -> None:
    spec = MusicSpectrum()
    chunk = _stereo_pcm(150.0, 0.05, seconds=0.06)
    for _ in range(6):
        spec.feed(chunk)
        frame = spec.step(0.02)
    assert frame.active is True
    assert 0.15 < max(frame.bands) < 0.95


def test_bad_pcm_and_nan_do_not_crash() -> None:
    spec = MusicSpectrum()
    spec.feed(b"")
    spec.feed(b"\x01\x02\x03")
    nan_arr = np.array([float("nan"), float("inf"), 0.1, -0.1], dtype=np.float32)
    spec.feed_mono(nan_arr)
    frame = spec.step(-0.5)
    assert all(math.isfinite(b) for b in frame.bands)
