"""Bottom-edge modes of the island: plain wave and 3 music-driven styles."""

from __future__ import annotations

import math
from typing import NamedTuple

from friday.island_logic import LINE_GAP, blend_factor, smoothstep
from friday.music_spectrum import SpectrumFrame
from friday.transparency import parse_percent

EDGES: tuple[str, ...] = ("wave", "smooth", "contour", "bars", "pulse")
DEFAULT_EDGE = "wave"
MUSIC_EDGES = frozenset({"smooth", "contour", "bars", "pulse"})
DEFAULT_EDGE_SENSITIVITY = 50

CONTOUR_AMPLITUDE = 6.0
CONTOUR_EDGE = 0.1
CALM_STATES = frozenset({"loading", "idle"})
EXPAND_CUTOFF = 0.02

SMOOTH_MAX_DROP = 9.5
SMOOTH_RIPPLE = 0.7
SMOOTH_RADIUS_FACTOR = 1.6

BAR_MARGIN = 4.0
BAR_FILL = 0.58
BAR_MAX_DROP = 10.5
BAR_MIN_DROP = 0.3

PULSE_BASE_AMP = 1.4
PULSE_BASS_AMP = 6.8
PULSE_BASE_SPEED = 1.2
PULSE_ENERGY_SPEED = 4.8
PULSE_BASE_SPATIAL = 1.0
PULSE_TREBLE_SPATIAL = 0.9


class BarSpec(NamedTuple):
    u0: float
    u1: float
    bevel: float
    drop: float
    gap: float


def edge_or_default(name: str | None) -> str:
    """Return `name` if it is a known edge mode, otherwise DEFAULT_EDGE."""
    if isinstance(name, str) and name in EDGES:
        return name
    return DEFAULT_EDGE


def edge_sensitivity_or_default(value: object) -> int:
    """Return a valid 0..100 edge sensitivity percent, otherwise DEFAULT_EDGE_SENSITIVITY."""
    parsed = parse_percent(value)
    return parsed if parsed is not None else DEFAULT_EDGE_SENSITIVITY


MAX_EDGE_SCALE = 2.0  # edge_scale(100)


def max_edge_reach() -> float:
    """The farthest the music edge can move below the island body (px), at 100 % sensitivity."""
    deepest = max(
        SMOOTH_MAX_DROP + SMOOTH_RIPPLE,
        BAR_MAX_DROP,
        CONTOUR_AMPLITUDE,
        PULSE_BASE_AMP + PULSE_BASS_AMP,
    )
    return deepest * MAX_EDGE_SCALE


def edge_scale(percent: int) -> float:
    """Map 0..100 edge sensitivity percent to amplitude scale (50 -> 1.0)."""
    return min(max(int(percent), 0), 100) / 50.0


def is_music_edge(name: str) -> bool:
    return name in MUSIC_EDGES


def should_show_music(edge: str, state: str, expand: float, active: bool) -> bool:
    """True only when music should drive the bottom edge right now."""
    return (
        edge in MUSIC_EDGES
        and state in CALM_STATES
        and expand <= EXPAND_CUTOFF
        and active
    )


def smooth_shift(
    u: float, edge_w: float, bands: tuple[float, ...], phase: float, scale: float = 1.0
) -> float:
    """Vertical shift (px, positive = down) for the continuous spectrum wave."""
    if edge_w <= 0:
        raise ValueError("edge_w must be positive")
    if not bands:
        return 0.0
    p = min(max(u / edge_w, 0.0), 1.0)
    level = smooth_level(p, bands)
    return smooth_offset(p, math.sin(math.pi * p), level, phase, max(0.0, scale))


def smooth_level(p: float, bands: tuple[float, ...]) -> float:
    """Weighted spectrum at normalized p, independent of ripple phase."""
    m = len(bands)
    if not m:
        return 0.0
    radius = SMOOTH_RADIUS_FACTOR / m
    total_w = 0.0
    weighted = 0.0
    for k, val in enumerate(bands):
        center = (k + 0.5) / m
        dist = abs(p - center) / radius
        if dist < 1.0:
            w = 0.5 * (1.0 + math.cos(math.pi * dist))
            total_w += w
            weighted += w * min(max(val, 0.0), 1.0)
    return weighted / total_w if total_w > 0.0 else 0.0


def smooth_offset(
    p: float, taper: float, level: float, phase: float, scale: float
) -> float:
    """Add the phase-specific ripple to a sampled level at nonnegative scale."""
    ripple = SMOOTH_RIPPLE * math.sin(2.0 * math.pi * 1.8 * p + phase)
    return taper * (SMOOTH_MAX_DROP * level + ripple) * scale


def _contour_value(u: float, bands: tuple[float, ...]) -> float:
    count = len(bands)
    if count == 0:
        return 0.0
    if count == 1:
        return bands[0]
    pos = min(max(u, 0.0), 1.0) * count - 0.5
    if pos <= 0.0:
        return bands[0]
    if pos >= count - 1:
        return bands[-1]
    i = int(pos)
    t = (1.0 - math.cos(math.pi * (pos - i))) / 2.0
    return bands[i] + (bands[i + 1] - bands[i]) * t


def contour_shift(
    u: float, edge_w: float, bands: tuple[float, ...], scale: float = 1.0
) -> float:
    """Vertical shift (px, positive = down) using piecewise-cosine band contour."""
    if edge_w <= 0:
        raise ValueError("edge_w must be positive")
    if not bands:
        return 0.0
    p = min(max(u / edge_w, 0.0), 1.0)
    taper = smoothstep(p / CONTOUR_EDGE) * smoothstep((1.0 - p) / CONTOUR_EDGE)
    level = min(max(_contour_value(p, bands), 0.0), 1.0)
    return CONTOUR_AMPLITUDE * taper * level * max(0.0, scale)


def bar_specs(
    edge_w: float, bands: tuple[float, ...], blend: float, scale: float = 1.0
) -> list[BarSpec]:
    """Geometry of each equalizer bar along 0..edge_w."""
    if edge_w <= 2 * BAR_MARGIN or not bands or blend <= 0.0:
        return []
    k_blend = min(max(blend, 0.0), 1.0)
    s = max(0.0, scale)
    usable = edge_w - 2 * BAR_MARGIN
    m = len(bands)
    slot = usable / m
    bar_w = slot * BAR_FILL
    bevel = min(1.8, bar_w * 0.3)
    specs: list[BarSpec] = []
    for i, val in enumerate(bands):
        level = min(max(val, 0.0), 1.0)
        u0 = BAR_MARGIN + i * slot + (slot - bar_w) * 0.5
        u1 = u0 + bar_w
        u_mid = (u0 + bar_w * 0.5) / edge_w
        taper = 0.45 + 0.55 * math.sin(math.pi * u_mid)
        drop = BAR_MAX_DROP * level * taper * k_blend * s
        gap = 0.75 * LINE_GAP * math.sin(math.pi * u_mid)
        specs.append(BarSpec(u0=u0, u1=u1, bevel=bevel, drop=drop, gap=gap))
    return specs


def pulse_wave(
    calm_amp: float,
    calm_spatial: float,
    bass: float,
    energy: float,
    treble: float,
    blend: float,
    scale: float = 1.0,
) -> tuple[float, float, float]:
    """Return blended (amplitude, spatial, speed) for the beat-pulse wave mode."""
    k = min(max(blend, 0.0), 1.0)
    b = min(max(bass, 0.0), 1.0)
    e = min(max(energy, 0.0), 1.0)
    t = min(max(treble, 0.0), 1.0)
    target_amp = (PULSE_BASE_AMP + PULSE_BASS_AMP * b) * max(0.0, scale)
    target_spatial = PULSE_BASE_SPATIAL + PULSE_TREBLE_SPATIAL * t
    target_speed = PULSE_BASE_SPEED + PULSE_ENERGY_SPEED * e
    amp = calm_amp + (target_amp - calm_amp) * k
    spatial = calm_spatial + (target_spatial - calm_spatial) * k
    return amp, spatial, target_speed


EQ_BLEND_RATE = 8.0
EQ_SMOOTH_RATE = 28.0
EQ_PHASE_BASE = 2.0
EQ_PHASE_ENERGY = 3.0


def ease_spectrum(
    current: SpectrumFrame, target: SpectrumFrame, dt: float
) -> SpectrumFrame:
    """Move smoothed spectrum values toward `target` over `dt` seconds."""
    k = blend_factor(dt, EQ_SMOOTH_RATE)
    bands = tuple(c + (t - c) * k for c, t in zip(current.bands, target.bands))
    bass = current.bass + (target.bass - current.bass) * k
    energy = current.energy + (target.energy - current.energy) * k
    treble = current.treble + (target.treble - current.treble) * k
    return SpectrumFrame(
        bands=bands,
        bass=bass,
        energy=energy,
        treble=treble,
        active=target.active,
    )


def ease_blend(current: float, want_eq: bool, dt: float) -> float:
    """Smoothly move eq_blend toward 1.0 (active) or 0.0 (calm wave)."""
    target = 1.0 if want_eq else 0.0
    nxt = current + (target - current) * blend_factor(dt, EQ_BLEND_RATE)
    return target if abs(target - nxt) < 0.002 else nxt


def format_spectrum_line(frame: SpectrumFrame) -> str | None:
    """Serialize a SpectrumFrame to one stdin command line (without trailing newline)."""
    if not frame.active:
        return "eq 0"
    vals = (frame.bass, frame.energy, frame.treble, *frame.bands)
    if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in vals):
        return None
    nums = " ".join(f"{min(max(float(v), 0.0), 1.0):.3f}" for v in vals)
    return f"eq 1 {nums}"


def parse_spectrum_line(arg: str) -> SpectrumFrame | None:
    """Parse arguments of an `eq <...>` stdin command; returns None on invalid input."""
    parts = arg.split()
    if not parts:
        return None
    if parts[0] == "0":
        return SpectrumFrame((0.0,) * 10, 0.0, 0.0, 0.0, False)
    if parts[0] != "1" or len(parts) < 6:
        return None
    try:
        vals = [float(x) for x in parts[1:]]
    except ValueError:
        return None
    if not all(math.isfinite(v) for v in vals):
        return None
    clamped = [min(max(v, 0.0), 1.0) for v in vals]
    return SpectrumFrame(
        bands=tuple(clamped[3:]),
        bass=clamped[0],
        energy=clamped[1],
        treble=clamped[2],
        active=True,
    )
