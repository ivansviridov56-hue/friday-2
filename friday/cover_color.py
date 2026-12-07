"""Picks one accent colour from a cover for the music circle and its tooltip (stage 19e-2)."""

from __future__ import annotations

import colorsys
import io
import logging

logger = logging.getLogger(__name__)

SAMPLE_SIDE = 48  # the cover is shrunk to this before counting pixels
HUE_BUCKETS = 12
GRAY_BELOW = 0.12  # pixels with less saturation than this are gray, they do not vote for a hue
MIN_VIVID_SHARE = 0.04  # a cover with less colour than this (by weight per pixel) counts as gray
# Keep the colour usable as a glow on a dark window: not too dull, not too dark.
SATURATION_RANGE = (0.45, 0.95)
VALUE_RANGE = (0.60, 0.95)
GRAY_RANGE = (0.50, 0.80)


def _clamp(value: float, low_high: tuple[float, float]) -> float:
    return min(low_high[1], max(low_high[0], value))


def dominant_color(data: bytes | None) -> tuple[int, int, int] | None:
    """The strongest colour of a PNG / JPEG cover as (r, g, b); None if it cannot be read."""
    if not data:
        return None
    try:
        from PIL import Image

        with Image.open(io.BytesIO(data)) as img:
            small = img.convert("RGB")
        small.thumbnail((SAMPLE_SIDE, SAMPLE_SIDE), Image.Resampling.BILINEAR)
        raw = small.tobytes()
    except Exception:
        logger.debug("Cover colour: image not readable", exc_info=True)
        return None
    count = len(raw) // 3
    if count == 0:
        return None
    weights = [0.0] * HUE_BUCKETS
    sums = [[0.0, 0.0, 0.0] for _ in range(HUE_BUCKETS)]
    brightness = 0.0
    for i in range(0, count * 3, 3):
        r, g, b = raw[i], raw[i + 1], raw[i + 2]
        h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
        brightness += v
        if s < GRAY_BELOW:
            continue
        w = s * v
        k = int(h * HUE_BUCKETS) % HUE_BUCKETS
        weights[k] += w
        sums[k][0] += r * w
        sums[k][1] += g * w
        sums[k][2] += b * w
    best = max(range(HUE_BUCKETS), key=lambda k: weights[k])
    if weights[best] / count < MIN_VIVID_SHARE:
        gray = round(_clamp(brightness / count, GRAY_RANGE) * 255)
        return (gray, gray, gray)
    r, g, b = (c / weights[best] / 255 for c in sums[best])
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    r, g, b = colorsys.hsv_to_rgb(h, _clamp(s, SATURATION_RANGE), _clamp(v, VALUE_RANGE))
    return (round(r * 255), round(g * 255), round(b * 255))
