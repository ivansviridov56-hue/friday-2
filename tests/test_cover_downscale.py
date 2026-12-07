import base64
import io

from PIL import Image

from friday.cover_data import MAX_COVER_SIDE, to_data_url


def _encode(size: tuple[int, int], fmt: str, mode: str = "RGB") -> bytes:
    buf = io.BytesIO()
    Image.new(mode, size, (200, 40, 40) if mode == "RGB" else (200, 40, 40, 128)).save(buf, fmt)
    return buf.getvalue()


def _decode(url: str) -> Image.Image:
    payload = url.split(",", 1)[1]
    return Image.open(io.BytesIO(base64.b64decode(payload)))


def test_large_square_cover_is_shrunk_to_limit():
    img = _decode(to_data_url(_encode((1000, 1000), "PNG")))
    assert img.size == (MAX_COVER_SIDE, MAX_COVER_SIDE)


def test_aspect_ratio_is_kept():
    img = _decode(to_data_url(_encode((1200, 600), "JPEG")))
    assert img.size == (MAX_COVER_SIDE, MAX_COVER_SIDE // 2)


def test_small_cover_is_not_upscaled_and_stays_untouched():
    raw = _encode((120, 120), "PNG")
    url = to_data_url(raw)
    assert url == "data:image/png;base64," + base64.b64encode(raw).decode()


def test_big_jpeg_stays_jpeg_and_gets_smaller():
    raw = _encode((1000, 1000), "JPEG")
    url = to_data_url(raw)
    assert url.startswith("data:image/jpeg;base64,")
    assert len(base64.b64decode(url.split(",", 1)[1])) < len(raw)


def test_png_with_alpha_keeps_png_and_transparency():
    url = to_data_url(_encode((800, 800), "PNG", mode="RGBA"))
    assert url.startswith("data:image/png;base64,")
    assert _decode(url).mode == "RGBA"


def test_broken_image_falls_back_to_original_bytes():
    broken = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
    assert to_data_url(broken) == "data:image/png;base64," + base64.b64encode(broken).decode()
