import colorsys
import io

from PIL import Image

from friday.cover_color import dominant_color


def png(pixels: list[tuple[int, int, int]], width: int, height: int) -> bytes:
    img = Image.new("RGB", (width, height))
    img.putdata(pixels)
    out = io.BytesIO()
    img.save(out, "PNG")
    return out.getvalue()


def solid(color: tuple[int, int, int]) -> bytes:
    return png([color] * 100, 10, 10)


def hue(color: tuple[int, int, int]) -> float:
    return colorsys.rgb_to_hsv(*(c / 255 for c in color))[0]


def test_red_cover_gives_red():
    r, g, b = dominant_color(solid((220, 40, 30)))
    assert r > 200 and g < 120 and b < 120


def test_the_larger_colour_wins():
    pixels = [(30, 90, 220)] * 80 + [(220, 40, 30)] * 20
    r, g, b = dominant_color(png(pixels, 10, 10))
    assert b > r and b > g


def test_a_small_vivid_area_beats_a_big_gray_one():
    pixels = [(120, 120, 120)] * 85 + [(30, 200, 70)] * 15
    r, g, b = dominant_color(png(pixels, 10, 10))
    assert g > r and g > b


def test_dull_colour_is_lifted_so_the_glow_is_visible():
    color = dominant_color(solid((70, 50, 50)))
    _, s, v = colorsys.rgb_to_hsv(*(c / 255 for c in color))
    assert s >= 0.44 and v >= 0.59


def test_hue_is_kept():
    color = dominant_color(solid((40, 200, 60)))
    assert abs(hue(color) - hue((40, 200, 60))) < 0.03


def test_gray_cover_stays_gray_and_not_black():
    r, g, b = dominant_color(solid((20, 20, 20)))
    assert r == g == b and r >= 127


def test_unreadable_or_empty_data_gives_none():
    assert dominant_color(None) is None
    assert dominant_color(b"") is None
    assert dominant_color(b"not an image") is None


def test_jpeg_works_too():
    out = io.BytesIO()
    Image.new("RGB", (64, 64), (200, 30, 40)).save(out, "JPEG")
    r, g, b = dominant_color(out.getvalue())
    assert r > 180 and g < 120
