import math

import pytest

from friday.eye_geometry import (
    EyeExpression,
    EyeSide,
    blend_eye_expression,
    blend_eye_side,
    expression_to_shapes,
    eye_outlines,
    eye_polygon,
)


def _bounds(pts: list[tuple[float, float]]) -> tuple[float, float, float, float]:
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return min(xs), max(xs), min(ys), max(ys)


def test_neutral_outlines_are_closed_finite_and_mirrored():
    left, right = eye_outlines(EyeExpression(), 5.0, 9.0, 5.5)
    assert len(left) >= 20
    assert len(left) == len(right)
    assert left[0] == left[-1]
    assert right[0] == right[-1]
    for (lx, ly), (rx, ry) in zip(left, right):
        assert math.isfinite(lx) and math.isfinite(ly)
        assert math.isfinite(rx) and math.isfinite(ry)
    l_min_x, l_max_x, l_min_y, l_max_y = _bounds(left)
    r_min_x, r_max_x, r_min_y, r_max_y = _bounds(right)
    assert (l_min_x + l_max_x) / 2 == pytest.approx(-(r_min_x + r_max_x) / 2)
    assert l_min_y == pytest.approx(r_min_y)
    assert l_max_y == pytest.approx(r_max_y)


def test_top_lid_and_slant_shape_angry_and_sad_brows():
    neutral = eye_polygon(0.0, 0.0, 6.0, 10.0)
    angry_left = eye_polygon(0.0, 0.0, 6.0, 10.0, EyeSide(top_lid=0.35, top_slant=22.0))
    sad_left = eye_polygon(0.0, 0.0, 6.0, 10.0, EyeSide(top_lid=0.35, top_slant=-22.0))

    # Top lid lowers the highest point of the eye.
    assert min(y for _, y in angry_left) > min(y for _, y in neutral)

    # Angry left eye (\): right (inner) upper edge is lower (larger y) than left (outer).
    inner_angry = [y for x, y in angry_left if x > 1.0 and y < 2.0]
    outer_angry = [y for x, y in angry_left if x < -1.0 and y < 2.0]
    assert min(inner_angry) > min(outer_angry)

    # Sad left eye (/): outer (left) upper edge is lower (larger y) than inner (right).
    inner_sad = [y for x, y in sad_left if x > 1.0 and y < 2.0]
    outer_sad = [y for x, y in sad_left if x < -1.0 and y < 2.0]
    assert min(outer_sad) > min(inner_sad)


def test_bottom_arch_creates_upward_smiling_crescent():
    neutral = eye_polygon(0.0, 0.0, 7.0, 8.0)
    smile = eye_polygon(0.0, 0.0, 7.0, 8.0, EyeSide(bottom_arch=0.9))

    # Near the horizontal centre (|x| < 0.8), the bottom lifts sharply upward.
    center_bot_neutral = max(y for x, y in neutral if abs(x) < 0.8)
    center_bot_smile = max(y for x, y in smile if abs(x) < 0.8)
    edge_bot_smile = max(y for x, y in smile if abs(x) > 2.2)

    assert center_bot_smile < center_bot_neutral - 1.5
    assert center_bot_smile < edge_bot_smile


@pytest.mark.parametrize("top_lid", [0.0, 0.45, 0.9])
@pytest.mark.parametrize("bottom_lid", [0.0, 0.45, 0.9])
@pytest.mark.parametrize("bottom_arch", [0.0, 0.5, 1.0])
@pytest.mark.parametrize("h", [1.2, 4.0, 9.0, 12.0])
def test_extreme_eyelid_combinations_stay_valid_and_non_inverted(
    top_lid, bottom_lid, bottom_arch, h
):
    side = EyeSide(
        top_lid=top_lid,
        top_slant=25.0,
        bottom_lid=bottom_lid,
        bottom_arch=bottom_arch,
        corner_r=0.5,
    )
    pts = eye_polygon(0.0, 0.0, 6.0, h, side)
    assert pts[0] == pts[-1]
    assert all(math.isfinite(x) and math.isfinite(y) for x, y in pts)
    # Top edge precedes reversed bottom edge; each vertical slice must keep y_bot > y_top.
    half = (len(pts) - 1) // 2
    top_edge = pts[:half]
    bot_edge = list(reversed(pts[half:-1]))
    assert len(top_edge) == len(bot_edge)
    for (tx, ty), (bx, by) in zip(top_edge, bot_edge):
        assert tx == pytest.approx(bx)
        assert by > ty + 0.1


def test_head_angle_shifts_eye_centers_and_individual_tilt_rotates_in_place():
    tilted = EyeExpression(head_angle=12.0)
    left, right = eye_outlines(tilted, 5.0, 9.0, 5.5)
    l_cy = sum(y for _, y in left[:-1]) / (len(left) - 1)
    r_cy = sum(y for _, y in right[:-1]) / (len(right) - 1)
    assert l_cy < 0.0 and r_cy > 0.0

    # Individual tilt rotates around the eye's own centre without moving it vertically.
    indiv = eye_polygon(0.0, 0.0, 5.0, 10.0, EyeSide(tilt=20.0))
    xs = [x for x, _ in indiv[:-1]]
    ys = [y for _, y in indiv[:-1]]
    assert sum(xs) / len(xs) == pytest.approx(0.0, abs=1e-6)
    assert sum(ys) / len(ys) == pytest.approx(0.0, abs=1e-6)
    assert max(xs) > 2.6  # rotated tall rectangle expands horizontally


def test_blend_eye_side_and_expression():
    a = EyeExpression(
        left=EyeSide(top_lid=0.0, tilt=0.0),
        right=EyeSide(bottom_arch=0.0),
        dx=-2.0,
        head_angle=0.0,
        flash=0.0,
    )
    b = EyeExpression(
        left=EyeSide(top_lid=0.6, tilt=12.0),
        right=EyeSide(bottom_arch=0.8),
        dx=4.0,
        head_angle=10.0,
        flash=1.0,
    )
    assert blend_eye_expression(a, b, -0.5) == a
    assert blend_eye_expression(a, b, 1.5) == b
    assert blend_eye_side(a.left, b.left, 0.0) == a.left
    assert blend_eye_side(a.left, b.left, 1.0) == b.left

    mid = blend_eye_expression(a, b, 0.5)
    assert mid.dx == pytest.approx(1.0)
    assert mid.head_angle == pytest.approx(5.0)
    assert mid.flash == pytest.approx(0.5)
    assert mid.left.top_lid == pytest.approx(0.3)
    assert mid.left.tilt == pytest.approx(6.0)
    assert mid.right.bottom_arch == pytest.approx(0.4)


def test_expression_to_shapes_stays_drawable():
    expr = EyeExpression(
        left=EyeSide(top_lid=0.7, w_mul=1.3, h_mul=0.6, corner_r=0.4),
        right=EyeSide(bottom_arch=0.9, w_mul=1.2, h_mul=0.9),
        dx=2.0,
        dy=-1.0,
        gap_mul=0.85,
        head_angle=-8.0,
    )
    shapes = expression_to_shapes(expr, 5.0, 9.0, 5.5)
    assert len(shapes) == 2
    for _, _, w, h, r in shapes:
        assert w > 0.0 and h > 0.0
        assert 0.0 <= r <= min(w, h) / 2.0 + 1e-9
