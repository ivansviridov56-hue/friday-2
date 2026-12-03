"""Island view "matte": a fine noise tile for the body (PNG made at start)."""

from __future__ import annotations

import io
import random
from collections.abc import Mapping

from PIL import Image

NOISE_ENV = "FRIDAY_ISLAND_NOISE"
LEVELS = ("strong", "light")
NOISE_ALPHAS = {"strong": 14, "light": 18}  # strongest grain pixel, 0..255
LIGHT_DENSITY = 0.3  # share of grain pixels in the "light" level


def noise_level_from_env(env: Mapping[str, str]) -> str | None:
    """ "1" and "strong" -> strong, "light" -> light, anything else -> off."""
    value = env.get(NOISE_ENV, "").strip().lower()
    if value in ("1", "strong"):
        return "strong"
    if value == "light":
        return "light"
    return None


def noise_from_env(env: Mapping[str, str]) -> bool:
    return noise_level_from_env(env) is not None


def tile_size(width: float, height: float, dpr: float) -> tuple[int, int]:
    """Physical pixels of a window: fillItem maps the texture 1:1."""
    scale = dpr if dpr > 0 else 1.0
    return max(1, round(width * scale)), max(1, round(height * scale))


def make_noise_png(
    width: int, height: int, seed: int = 1, level: str = "strong"
) -> bytes:
    if width < 1 or height < 1:
        raise ValueError("size must be positive")
    if level not in LEVELS:
        raise ValueError(f"unknown noise level: {level}")
    top = NOISE_ALPHAS[level]
    rng = random.Random(seed)
    if level == "strong":
        pixels = [
            (
                (255, 255, 255, rng.randint(0, top))
                if rng.random() < 0.5
                else (0, 0, 0, rng.randint(0, top))
            )
            for _ in range(width * height)
        ]
    else:
        pixels = [
            (
                (255, 255, 255, rng.randint(0, top))
                if rng.random() < LIGHT_DENSITY
                else (0, 0, 0, 0)
            )
            for _ in range(width * height)
        ]
    image = Image.new("RGBA", (width, height))
    image.putdata(pixels)
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return buf.getvalue()


NOISE_CHOICES = ("off", "light", "strong")


def noise_choice_from_env(env: Mapping[str, str]) -> str:
    return noise_level_from_env(env) or "off"


def noise_level_or_none(value: object) -> str | None:
    """'light' / 'strong' -> itself, anything else (including 'off') -> None."""
    return value if isinstance(value, str) and value in LEVELS else None
