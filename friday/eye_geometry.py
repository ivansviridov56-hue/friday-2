"""Expressive eye poses and smooth polygon outlines for the island: pure logic, no Qt."""

from __future__ import annotations

import math
from typing import NamedTuple

Point = tuple[float, float]
Shape = tuple[float, float, float, float, float]

OUTLINE_STEPS = 13  # samples across top and bottom edges of one eye
_U_SAMPLES = tuple(
    -math.cos(math.pi * i / (OUTLINE_STEPS - 1)) for i in range(OUTLINE_STEPS)
)
MIN_SLICE_PX = 0.85
MAX_TILT_DEG = 35.0
MAX_SLANT_DEG = 35.0


def _clamp(value: float, lo: float, hi: float) -> float:
    return lo if value < lo else hi if value > hi else value


def _lerp(a: float, b: float, k: float) -> float:
    return a + (b - a) * k


def _smooth_max(a: float, b: float, k: float) -> float:
    if k <= 1e-6:
        return a if a >= b else b
    return 0.5 * (a + b + math.hypot(a - b, k))


def _smooth_min(a: float, b: float, k: float) -> float:
    if k <= 1e-6:
        return a if a <= b else b
    return 0.5 * (a + b - math.hypot(a - b, k))


class EyeSide(NamedTuple):
    """Per-eye expressive parameters relative to the neutral eye shape."""

    dx: float = 0.0
    dy: float = 0.0
    w_mul: float = 1.0
    h_mul: float = 1.0
    tilt: float = 0.0  # per-eye rotation in degrees (+ = clockwise)
    top_lid: float = 0.0  # 0..0.9: fraction covered from top
    top_slant: float = 0.0  # -35..35 deg: angle of the upper lid edge
    bottom_lid: float = 0.0  # 0..0.9: flat cover from bottom (squint)
    bottom_arch: float = 0.0  # 0..1.0: upward crescent curve from bottom (smile)
    corner_r: float = 1.0  # 0.2..1.0: corner roundness multiplier


class EyeExpression(NamedTuple):
    """Full expression for the pair of eyes."""

    left: EyeSide = EyeSide()
    right: EyeSide = EyeSide()
    dx: float = 0.0
    dy: float = 0.0
    gap_mul: float = 1.0
    head_angle: float = 0.0  # shared head tilt in degrees (+ = clockwise)
    flash: float = 0.0  # 0..1 brightness boost


def blend_eye_side(a: EyeSide, b: EyeSide, k: float) -> EyeSide:
    """Linearly interpolate between two `EyeSide` poses for k in 0..1."""
    k = _clamp(k, 0.0, 1.0)
    if k <= 0.0:
        return a
    if k >= 1.0:
        return b
    return EyeSide(
        dx=_lerp(a.dx, b.dx, k),
        dy=_lerp(a.dy, b.dy, k),
        w_mul=_lerp(a.w_mul, b.w_mul, k),
        h_mul=_lerp(a.h_mul, b.h_mul, k),
        tilt=_lerp(a.tilt, b.tilt, k),
        top_lid=_lerp(a.top_lid, b.top_lid, k),
        top_slant=_lerp(a.top_slant, b.top_slant, k),
        bottom_lid=_lerp(a.bottom_lid, b.bottom_lid, k),
        bottom_arch=_lerp(a.bottom_arch, b.bottom_arch, k),
        corner_r=_lerp(a.corner_r, b.corner_r, k),
    )


def blend_eye_expression(a: EyeExpression, b: EyeExpression, k: float) -> EyeExpression:
    """Linearly interpolate between two `EyeExpression` poses for k in 0..1."""
    k = _clamp(k, 0.0, 1.0)
    if k <= 0.0:
        return a
    if k >= 1.0:
        return b
    return EyeExpression(
        left=blend_eye_side(a.left, b.left, k),
        right=blend_eye_side(a.right, b.right, k),
        dx=_lerp(a.dx, b.dx, k),
        dy=_lerp(a.dy, b.dy, k),
        gap_mul=_lerp(a.gap_mul, b.gap_mul, k),
        head_angle=_lerp(a.head_angle, b.head_angle, k),
        flash=_lerp(a.flash, b.flash, k),
    )


def _capsule_half_y(x: float, hw: float, hh: float, r: float) -> float:
    flat_x = max(0.0, hw - r)
    ax = abs(x)
    if ax <= flat_x or r <= 1e-6:
        return hh
    dx_c = min(r, ax - flat_x)
    return (hh - r) + math.sqrt(max(0.0, r * r - dx_c * dx_c))


def eye_polygon(
    cx: float,
    cy: float,
    w: float,
    h: float,
    side: EyeSide = EyeSide(),
    angle_deg: float = 0.0,
) -> list[Point]:
    """Build a smooth, non-self-intersecting closed polygon for one eye."""
    w = max(1.2, w)
    h = max(1.0, h)
    hw = w / 2.0
    hh = h / 2.0
    r = min(hw, hh) * _clamp(side.corner_r, 0.2, 1.0)

    top_lid = _clamp(side.top_lid, 0.0, 0.9)
    top_slant = _clamp(side.top_slant, -MAX_SLANT_DEG, MAX_SLANT_DEG)
    bot_lid = _clamp(side.bottom_lid, 0.0, 0.9)
    bot_arch = _clamp(side.bottom_arch, 0.0, 1.0)
    has_top = top_lid > 1e-3 or abs(top_slant) > 0.1
    has_bot = bot_lid > 1e-3 or bot_arch > 1e-3

    top_center_y = -hh + h * top_lid
    top_tan = math.tan(math.radians(top_slant))
    bot_flat_y = hh - h * bot_lid

    k_top = min(0.45, 0.25 * min(hw, hh)) * _clamp(
        top_lid * 4.0 + abs(top_slant) / 15.0, 0.0, 1.0
    )
    k_bot = min(0.45, 0.25 * min(hw, hh)) * _clamp(
        bot_lid * 4.0 + bot_arch * 4.0, 0.0, 1.0
    )
    min_slice = min(MIN_SLICE_PX, 0.55 * h)

    top_pts: list[Point] = []
    bot_pts: list[Point] = []
    for u in _U_SAMPLES:
        x = hw * u
        y_half = _capsule_half_y(x, hw, hh, r)
        yt = -y_half
        yb = y_half
        if has_top:
            lid_y = top_center_y + x * top_tan
            yt = _smooth_max(yt, lid_y, k_top)
        if has_bot:
            arch_lift = h * (0.62 * bot_arch) * (1.0 - 0.85 * u * u)
            bot_cut = min(bot_flat_y, hh - arch_lift)
            yb = _smooth_min(yb, bot_cut, k_bot)
        if yb - yt < min_slice:
            mid = 0.5 * (yt + yb)
            yt = mid - 0.5 * min_slice
            yb = mid + 0.5 * min_slice
        top_pts.append((x, yt))
        bot_pts.append((x, yb))

    local = top_pts + list(reversed(bot_pts))
    total_deg = angle_deg + _clamp(side.tilt, -MAX_TILT_DEG, MAX_TILT_DEG)
    rad = math.radians(total_deg)
    cos_a = math.cos(rad)
    sin_a = math.sin(rad)
    rotated = [
        (cx + px * cos_a - py * sin_a, cy + px * sin_a + py * cos_a) for px, py in local
    ]
    if rotated[0] != rotated[-1]:
        rotated.append(rotated[0])
    return rotated


def _eye_centers_and_sizes(
    expr: EyeExpression,
    base_w: float,
    base_h: float,
    base_gap: float,
) -> tuple[tuple[float, float, float, float], tuple[float, float, float, float]]:
    gap = max(2.0, base_gap * _clamp(expr.gap_mul, 0.5, 1.6))
    rad = math.radians(expr.head_angle)
    gap_x = gap * math.cos(rad)
    tilt_y = gap * math.sin(rad)
    lx = -gap_x + expr.dx + expr.left.dx
    ly = -tilt_y + expr.dy + expr.left.dy
    rx = gap_x + expr.dx + expr.right.dx
    ry = tilt_y + expr.dy + expr.right.dy
    lw = max(1.2, base_w * max(0.25, expr.left.w_mul))
    lh = max(0.8, base_h * max(0.08, expr.left.h_mul))
    rw = max(1.2, base_w * max(0.25, expr.right.w_mul))
    rh = max(0.8, base_h * max(0.08, expr.right.h_mul))
    return (lx, ly, lw, lh), (rx, ry, rw, rh)


def eye_outlines(
    expr: EyeExpression,
    base_w: float,
    base_h: float,
    base_gap: float,
) -> tuple[list[Point], list[Point]]:
    """Return closed (left_outline, right_outline) polygons in icon coordinates."""
    (lx, ly, lw, lh), (rx, ry, rw, rh) = _eye_centers_and_sizes(
        expr, base_w, base_h, base_gap
    )
    left = eye_polygon(lx, ly, lw, lh, expr.left, expr.head_angle)
    right = eye_polygon(rx, ry, rw, rh, expr.right, expr.head_angle)
    return left, right


def expression_to_shapes(
    expr: EyeExpression,
    base_w: float,
    base_h: float,
    base_gap: float,
) -> list[Shape]:
    """Convert `EyeExpression` into two bounding rounded-rectangle shapes."""
    (lx, ly, lw, lh), (rx, ry, rw, rh) = _eye_centers_and_sizes(
        expr, base_w, base_h, base_gap
    )
    shapes: list[Shape] = []
    for cx, cy, w, h, side in (
        (lx, ly, lw, lh, expr.left),
        (rx, ry, rw, rh, expr.right),
    ):
        top_lid = _clamp(side.top_lid, 0.0, 0.9)
        bot_lid = _clamp(side.bottom_lid, 0.0, 0.9)
        bot_arch = _clamp(side.bottom_arch, 0.0, 1.0)
        h_eff = max(0.8, h * (1.0 - 0.75 * top_lid - 0.55 * bot_lid - 0.25 * bot_arch))
        cy_eff = cy + h * 0.35 * (top_lid - bot_lid - 0.4 * bot_arch)
        r_eff = min(w, h_eff) * 0.5 * _clamp(side.corner_r, 0.2, 1.0)
        shapes.append((cx, cy_eff, w, h_eff, r_eff))
    return shapes
