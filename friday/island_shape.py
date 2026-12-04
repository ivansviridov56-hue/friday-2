"""Outline of the island as lists of points (pure geometry, no Qt).

The window only draws these points; the rules of the shape live here, so tests can check them.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence

from friday.island_edges import (
    BAR_MIN_DROP,
    bar_specs,
    contour_shift,
    pulse_wave,
    smooth_shift,
)
from friday.island_logic import edge_gap, wave_offset
from friday.music_spectrum import SpectrumFrame

FLARE = 10  # the concave curve that joins the island to the top edge of the screen
RADIUS = 14  # rounding of the bottom corners
ARC_STEPS = 6
FLARE_STEPS = 6
WAVE_STEP = 3  # px between the points of the wavy edge
WAVE_LAG = 0.5  # the light line follows the edge a little later (radians)

Point = tuple[float, float]


def _check(window_w: float, body_w: float) -> None:
    if body_w <= 2 * RADIUS:
        raise ValueError("the body must be wider than its two corners")
    if window_w < body_w + 2 * FLARE:
        raise ValueError("the window must fit the body and both flares")


def _bezier(p0: Point, p1: Point, p2: Point, steps: int) -> list[Point]:
    points = []
    for i in range(steps + 1):
        t = i / steps
        a, b, c = (1 - t) ** 2, 2 * (1 - t) * t, t * t
        points.append(
            (a * p0[0] + b * p1[0] + c * p2[0], a * p0[1] + b * p1[1] + c * p2[1])
        )
    return points


def _edge_segments(edge_w: float) -> int:
    n = max(2, math.ceil(edge_w / WAVE_STEP))
    return n + (n % 2)  # an even count keeps the middle point and the symmetry


def body_outline(
    window_w: float,
    body_w: float,
    body_h: float,
    amplitude: float,
    spatial: float,
    phase: float,
) -> list[Point]:
    """Closed outline of the island body, from the left flare round to the right flare."""
    _check(window_w, body_w)
    x0 = (window_w - (body_w + 2 * FLARE)) / 2
    left = x0 + FLARE
    right = left + body_w
    corner_y = body_h - RADIUS
    edge_x0, edge_w = left + RADIUS, body_w - 2 * RADIUS

    points = _bezier((x0, 0.0), (left, 0.0), (left, float(FLARE)), FLARE_STEPS)
    for k in range(ARC_STEPS + 1):
        a = math.pi - (math.pi / 2) * k / ARC_STEPS
        points.append((edge_x0 + RADIUS * math.cos(a), corner_y + RADIUS * math.sin(a)))
    n = _edge_segments(edge_w)
    for i in range(1, n):
        u = edge_w * i / n
        points.append(
            (edge_x0 + u, body_h + wave_offset(u, edge_w, phase, amplitude, spatial))
        )
    for m in range(ARC_STEPS + 1):
        b = (math.pi / 2) - (math.pi / 2) * m / ARC_STEPS
        points.append(
            (right - RADIUS + RADIUS * math.cos(b), corner_y + RADIUS * math.sin(b))
        )
    points += _bezier(
        (right, float(FLARE)), (right, 0.0), (right + FLARE, 0.0), FLARE_STEPS
    )
    return points


def light_line(
    window_w: float,
    body_w: float,
    body_h: float,
    amplitude: float,
    spatial: float,
    phase: float,
) -> list[Point]:
    """The thin light line under the wavy edge, a little later in phase and above the edge."""
    _check(window_w, body_w)
    left = (window_w - (body_w + 2 * FLARE)) / 2 + FLARE
    edge_x0, edge_w = left + RADIUS, body_w - 2 * RADIUS
    n = _edge_segments(edge_w)
    points = []
    for i in range(n + 1):
        u = edge_w * i / n
        shift = wave_offset(u, edge_w, phase - WAVE_LAG, amplitude, spatial)
        points.append((edge_x0 + u, body_h + shift - edge_gap(u, edge_w)))
    return points


def _caps(
    window_w: float, body_w: float, body_h: float
) -> tuple[list[Point], list[Point], float, float]:
    x0 = (window_w - (body_w + 2 * FLARE)) / 2
    left = x0 + FLARE
    right = left + body_w
    corner_y = body_h - RADIUS
    edge_x0, edge_w = left + RADIUS, body_w - 2 * RADIUS
    head = _bezier((x0, 0.0), (left, 0.0), (left, float(FLARE)), FLARE_STEPS)
    for k in range(ARC_STEPS + 1):
        a = math.pi - (math.pi / 2) * k / ARC_STEPS
        head.append((edge_x0 + RADIUS * math.cos(a), corner_y + RADIUS * math.sin(a)))
    tail: list[Point] = []
    for m in range(ARC_STEPS + 1):
        b = (math.pi / 2) - (math.pi / 2) * m / ARC_STEPS
        tail.append(
            (right - RADIUS + RADIUS * math.cos(b), corner_y + RADIUS * math.sin(b))
        )
    tail += _bezier(
        (right, float(FLARE)), (right, 0.0), (right + FLARE, 0.0), FLARE_STEPS
    )
    return head, tail, edge_x0, edge_w


def _curve_geometry(
    window_w: float,
    body_w: float,
    body_h: float,
    calm: tuple[float, float, float],
    shift_fn: Callable[[float, float, float], float],
    blend: float,
) -> tuple[list[Point], list[Point]]:
    amp, spatial, calm_phase = calm
    head, tail, edge_x0, edge_w = _caps(window_w, body_w, body_h)
    n = _edge_segments(edge_w)
    mid: list[Point] = []
    for i in range(1, n):
        u = edge_w * i / n
        c_sh = wave_offset(u, edge_w, calm_phase, amp, spatial)
        e_sh = shift_fn(u, edge_w, 0.0)
        mid.append((edge_x0 + u, body_h + c_sh + (e_sh - c_sh) * blend))
    line: list[Point] = []
    for i in range(n + 1):
        u = edge_w * i / n
        c_sh = wave_offset(u, edge_w, calm_phase - WAVE_LAG, amp, spatial)
        e_sh = shift_fn(u, edge_w, WAVE_LAG)
        sh = c_sh + (e_sh - c_sh) * blend
        line.append((edge_x0 + u, body_h + sh - edge_gap(u, edge_w)))
    return head + mid + tail, line


def _bars_geometry(
    window_w: float,
    body_w: float,
    body_h: float,
    calm: tuple[float, float, float],
    bands: tuple[float, ...],
    blend: float,
    scale: float = 1.0,
) -> tuple[list[Point], list[Point]]:
    amp, spatial, calm_phase = calm
    head, tail, edge_x0, edge_w = _caps(window_w, body_w, body_h)
    specs = bar_specs(edge_w, bands, blend, scale)
    if not specs:
        return body_outline(window_w, body_w, body_h, *calm), light_line(
            window_w, body_w, body_h, *calm
        )
    rest = 1.0 - blend
    mid: list[Point] = []
    line: list[Point] = [(edge_x0, body_h)]
    for bar in specs:
        base0 = body_h + rest * wave_offset(bar.u0, edge_w, calm_phase, amp, spatial)
        base1 = body_h + rest * wave_offset(bar.u1, edge_w, calm_phase, amp, spatial)
        x0, x1 = edge_x0 + bar.u0, edge_x0 + bar.u1
        if bar.drop >= BAR_MIN_DROP:
            top_mid = 0.5 * (base0 + base1)
            mid.extend(
                [
                    (x0, base0),
                    (x0 + bar.bevel * 0.3, top_mid + bar.drop * 0.65),
                    (x0 + bar.bevel, top_mid + bar.drop),
                    (x1 - bar.bevel, top_mid + bar.drop),
                    (x1 - bar.bevel * 0.3, top_mid + bar.drop * 0.65),
                    (x1, base1),
                ]
            )
            line.extend(
                [
                    (x0, base0 - bar.gap),
                    (x0 + bar.bevel, top_mid + bar.drop - bar.gap),
                    (x1 - bar.bevel, top_mid + bar.drop - bar.gap),
                    (x1, base1 - bar.gap),
                ]
            )
        else:
            mid.extend([(x0, base0), (x1, base1)])
            line.extend([(x0, base0 - bar.gap), (x1, base1 - bar.gap)])
    line.append((edge_x0 + edge_w, body_h))
    return head + mid + tail, line


def edge_geometry(
    window_w: float,
    body_w: float,
    body_h: float,
    edge: str,
    calm: tuple[float, float, float],
    spectrum: SpectrumFrame | None = None,
    eq_phase: float = 0.0,
    blend: float = 0.0,
    scale: float = 1.0,
) -> tuple[list[Point], list[Point]]:
    """Outline and light line for the given bottom-edge mode and blend (0..1)."""
    _check(window_w, body_w)
    k = min(max(blend, 0.0), 1.0)
    s = max(0.0, scale)
    if spectrum is None or k <= 0.0 or edge == "wave":
        return body_outline(window_w, body_w, body_h, *calm), light_line(
            window_w, body_w, body_h, *calm
        )
    if edge == "pulse":
        amp, spatial, _ = pulse_wave(
            calm[0], calm[1], spectrum.bass, spectrum.energy, spectrum.treble, k, s
        )
        return body_outline(
            window_w, body_w, body_h, amp, spatial, calm[2]
        ), light_line(window_w, body_w, body_h, amp, spatial, calm[2])
    if edge == "smooth":
        return _curve_geometry(
            window_w,
            body_w,
            body_h,
            calm,
            lambda u, ew, lag: smooth_shift(u, ew, spectrum.bands, eq_phase - lag, s),
            k,
        )
    if edge == "contour":
        return _curve_geometry(
            window_w,
            body_w,
            body_h,
            calm,
            lambda u, ew, _lag: contour_shift(u, ew, spectrum.bands, s),
            k,
        )
    if edge == "bars":
        return _bars_geometry(window_w, body_w, body_h, calm, spectrum.bands, k, s)
    return body_outline(window_w, body_w, body_h, *calm), light_line(
        window_w, body_w, body_h, *calm
    )


def _signed_area(points: Sequence[Point]) -> float:
    n = len(points)
    total = 0.0
    for i in range(n):
        x1, y1 = points[i]
        x2, y2 = points[(i + 1) % n]
        total += x1 * y2 - x2 * y1
    return 0.5 * total


def inset_outline(points: Sequence[Point], inset: float = 0.8) -> list[Point]:
    """Shrink a top-anchored outline inward by `inset` px, keeping y=0 flush."""
    if inset <= 0.0 or len(points) < 3:
        return list(points)
    sign = 1.0 if _signed_area(points) < 0.0 else -1.0
    n = len(points)

    def edge_normal(a: Point, b: Point) -> Point:
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dy)
        if length <= 1e-6:
            return (0.0, 0.0)
        return (sign * dy / length, -sign * dx / length)

    result: list[Point] = []
    for i, (px, py) in enumerate(points):
        if i == 0:
            result.append((px + inset, 0.0))
            continue
        if i == n - 1:
            result.append((px - inset, 0.0))
            continue
        n1 = edge_normal(points[i - 1], points[i])
        n2 = edge_normal(points[i], points[i + 1])
        nx, ny = n1[0] + n2[0], n1[1] + n2[1]
        nlen = math.hypot(nx, ny)
        if nlen <= 1e-6:
            result.append((px, max(0.0, py)))
            continue
        ux, uy = nx / nlen, ny / nlen
        dot = max(0.5, ux * n1[0] + uy * n1[1])
        dist = min(inset / dot, inset * 1.5)
        result.append((px + ux * dist, max(0.0, py + uy * dist)))
    return result
