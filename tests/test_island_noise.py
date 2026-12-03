import io

import pytest
from PIL import Image

from friday.island_noise import (
    NOISE_ALPHA,
    make_noise_png,
    noise_from_env,
    tile_size,
)


def test_env_flag():
    assert noise_from_env({"FRIDAY_ISLAND_NOISE": "1"})
    assert noise_from_env({"FRIDAY_ISLAND_NOISE": " 1 "})
    assert not noise_from_env({})
    assert not noise_from_env({"FRIDAY_ISLAND_NOISE": "0"})


def test_tile_size_uses_dpr():
    assert tile_size(320, 120, 1.25) == (400, 150)
    assert tile_size(320, 120, 0) == (320, 120)
    assert tile_size(0, 0, 1.0) == (1, 1)


def test_png_has_requested_size_and_weak_alpha():
    data = make_noise_png(40, 20)
    image = Image.open(io.BytesIO(data))
    assert image.size == (40, 20)
    alphas = list(image.convert("RGBA").getchannel("A").tobytes())
    assert max(alphas) <= NOISE_ALPHA


def test_png_is_deterministic_per_seed():
    assert make_noise_png(16, 16, 3) == make_noise_png(16, 16, 3)
    assert make_noise_png(16, 16, 3) != make_noise_png(16, 16, 4)


def test_bad_size():
    with pytest.raises(ValueError):
        make_noise_png(0, 5)
