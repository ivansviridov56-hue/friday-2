"""Island view "matte": a fine noise tile for the body (PNG made at start)."""

from __future__ import annotations

import io
import random
from collections.abc import Mapping

from PIL import Image

NOISE_ENV = "FRIDAY_ISLAND_NOISE"
NOISE_ALPHA = 14  # strongest grain pixel, 0..255 (the probe used 40)


def noise_from_env(env: Mapping[str, str]) -> bool:
    return env.get(NOISE_ENV, "").strip() == "1"


def tile_size(width: float, height: float, dpr: float) -> tuple[int, int]:
    """Physical pixels of a window: fillItem maps the texture 1:1."""
    scale = dpr if dpr > 0 else 1.0
    return max(1, round(width * scale)), max(1, round(height * scale))


def make_noise_png(width: int, height: int, seed: int = 1) -> bytes:
    if width < 1 or height < 1:
        raise ValueError("size must be positive")
    rng = random.Random(seed)
    pixels = [
        (
            (255, 255, 255, rng.randint(0, NOISE_ALPHA))
            if rng.random() < 0.5
            else (0, 0, 0, rng.randint(0, NOISE_ALPHA))
        )
        for _ in range(width * height)
    ]
    image = Image.new("RGBA", (width, height))
    image.putdata(pixels)
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return buf.getvalue()
