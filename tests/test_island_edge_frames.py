"""Regression checks for shared edge sampling across frames and sizes."""
import math

import pytest

from friday import island_shape as shape
from friday.island_edges import contour_shift, smooth_shift
from friday.island_logic import edge_gap, wave_offset
from friday.music_spectrum import SpectrumFrame

AUDIO = SpectrumFrame((0.2, 0.9, 0.1, 0.7), 0.3, 0.4, 0.1, True)


@pytest.mark.parametrize("width", [150.0, 237.125, 460.0])
@pytest.mark.parametrize("mode", ["wave", "contour", "smooth"])
def test_shared_samples_match_scalar_outline_and_lagged_line(width, mode):
    amp, spatial, phase = 2.4, 1.7, 0.55
    h, eq, blend, scale = 45.25, 2.1, 0.72, 1.4
    outline, line = shape.edge_geometry(
        520, width, h, mode, (amp, spatial, phase), AUDIO, eq, blend, scale
    )
    span = width - 2 * shape.RADIUS
    n = math.ceil(span / shape.WAVE_STEP)
    n += n % 2
    assert len(line) == n + 1
    cap = shape.FLARE_STEPS + shape.ARC_STEPS + 2
    assert len(outline) == 2 * cap + n - 1
    for i in range(n + 1):
        u = span * i / n
        x = (520 - width) / 2 + shape.RADIUS + u
        for is_line in (False, True):
            lag = shape.WAVE_LAG if is_line else 0.0
            calm = wave_offset(u, span, phase - lag, amp, spatial)
            if mode == "smooth":
                offset = smooth_shift(u, span, AUDIO.bands, eq - lag, scale)
            elif mode == "contour":
                offset = contour_shift(u, span, AUDIO.bands, scale)
            else:
                offset = calm
            delta = (offset - calm) * blend
            if is_line:
                assert line[i] == (x, h + (calm + delta) - edge_gap(u, span))
            elif 0 < i < n:
                assert outline[cap + i - 1] == (x, h + calm + delta)


def test_same_size_reuses_caps_without_sharing_mutable_output(monkeypatch):
    from unittest.mock import Mock

    shape._caps.cache_clear()
    bezier = Mock(wraps=shape._bezier)
    monkeypatch.setattr(shape, "_bezier", bezier)
    args = (515, 171.75, 43.5)
    first = shape.body_outline(*args, 2, 1, 0)
    original = first.copy()
    first.clear()
    second = shape.body_outline(*args, 2, 1, 1)
    assert second != original
    assert second[0] == original[0]
    assert bezier.call_count == 2
    assert shape.body_outline(*args, 2, 1, 0) == original
    assert shape.body_outline(515, 171.75, 44.5, 2, 1, 0) != original
