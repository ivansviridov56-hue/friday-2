import io

import pytest
from PIL import Image

from friday.island_noise import (
    LEVELS,
    NOISE_ALPHAS,
    make_noise_png,
    noise_from_env,
    noise_level_from_env,
    tile_size,
)


def test_env_levels():
    assert noise_level_from_env({"FRIDAY_ISLAND_NOISE": "1"}) == "strong"
    assert noise_level_from_env({"FRIDAY_ISLAND_NOISE": " Strong "}) == "strong"
    assert noise_level_from_env({"FRIDAY_ISLAND_NOISE": "LIGHT"}) == "light"
    assert noise_level_from_env({}) is None
    assert noise_level_from_env({"FRIDAY_ISLAND_NOISE": "0"}) is None
    assert noise_level_from_env({"FRIDAY_ISLAND_NOISE": "x"}) is None


def test_env_flag():
    assert noise_from_env({"FRIDAY_ISLAND_NOISE": "light"})
    assert not noise_from_env({})


def test_tile_size_uses_dpr():
    assert tile_size(320, 120, 1.25) == (400, 150)
    assert tile_size(320, 120, 0) == (320, 120)
    assert tile_size(0, 0, 1.0) == (1, 1)


@pytest.mark.parametrize("level", LEVELS)
def test_png_has_requested_size_and_weak_alpha(level):
    image = Image.open(io.BytesIO(make_noise_png(40, 20, level=level)))
    assert image.size == (40, 20)
    alphas = list(image.convert("RGBA").getchannel("A").tobytes())
    assert max(alphas) <= NOISE_ALPHAS[level]


def test_light_is_sparser_than_strong():
    def visible(level):
        image = Image.open(io.BytesIO(make_noise_png(64, 64, level=level)))
        return sum(1 for a in image.convert("RGBA").getchannel("A").tobytes() if a)

    assert visible("light") < visible("strong")


def test_levels_differ():
    assert make_noise_png(16, 16, level="strong") != make_noise_png(
        16, 16, level="light"
    )


def test_png_is_deterministic_per_seed():
    assert make_noise_png(16, 16, 3) == make_noise_png(16, 16, 3)
    assert make_noise_png(16, 16, 3) != make_noise_png(16, 16, 4)


def test_bad_size_and_level():
    with pytest.raises(ValueError):
        make_noise_png(0, 5)
    with pytest.raises(ValueError):
        make_noise_png(5, 5, level="loud")
