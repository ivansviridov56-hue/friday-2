"""44c-2: the cover for the island panel."""

from __future__ import annotations

import base64
import io
from pathlib import Path

from PIL import Image

from friday.island_player import COVER_SIZE
from friday.panel_cover import (
    FILE_PREFIX,
    SCALE,
    PanelCoverWriter,
    data_url_bytes,
    render_cover,
    safe_cover_path,
)
from friday.ui_events import CoverChanged


def png_bytes(size=(300, 200), color=(200, 30, 30)) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, color).save(out, format="PNG")
    return out.getvalue()


def data_url(data: bytes, mime: str = "image/png") -> str:
    return f"data:{mime};base64,{base64.b64encode(data).decode()}"


def test_the_cover_is_a_square_of_the_agreed_size_with_round_corners() -> None:
    png = render_cover(png_bytes((300, 200)))
    assert png is not None
    image = Image.open(io.BytesIO(png))
    size = COVER_SIZE * SCALE
    assert image.size == (size, size)
    assert image.mode == "RGBA"
    assert image.getpixel((0, 0))[3] == 0  # the corner is cut away
    centre = image.getpixel((size // 2, size // 2))
    assert centre[3] == 255 and centre[0] > 150  # the picture is there, still red
    assert image.getpixel((size // 2, 0))[3] > 200  # the middle of an edge stays


def test_a_wide_picture_is_cropped_from_the_middle() -> None:
    wide = Image.new("RGB", (400, 100), (255, 0, 0))
    wide.paste((0, 0, 255), (150, 0, 250, 100))  # a blue square in the middle
    out = io.BytesIO()
    wide.save(out, format="PNG")
    png = render_cover(out.getvalue())
    assert png is not None
    image = Image.open(io.BytesIO(png))
    mid = image.getpixel((image.width // 2, image.height // 2))
    assert mid[2] > 200 and mid[0] < 60


def test_data_that_is_not_an_image_gives_nothing() -> None:
    assert render_cover(b"not an image") is None
    assert render_cover(b"") is None


def test_data_urls_are_decoded_only_when_they_look_right() -> None:
    raw = png_bytes((4, 4))
    assert data_url_bytes(data_url(raw)) == raw
    assert data_url_bytes(data_url(raw, "image/jpeg")) == raw
    assert data_url_bytes(None) is None
    assert data_url_bytes("") is None
    assert data_url_bytes("data:text/html;base64,AAAA") is None
    assert data_url_bytes("data:image/png;base64,@@@") is None
    assert data_url_bytes("data:image/png;base64,") is None


def test_only_our_own_cover_files_are_accepted(tmp_path: Path) -> None:
    folder = tmp_path / "cache"
    folder.mkdir()
    good = folder / f"{FILE_PREFIX}1.png"
    good.write_bytes(b"x")
    other = folder / "other.png"
    other.write_bytes(b"x")
    outside = tmp_path / f"{FILE_PREFIX}2.png"
    outside.write_bytes(b"x")
    assert safe_cover_path(str(good), folder) == good.resolve()
    assert safe_cover_path(str(other), folder) is None
    assert safe_cover_path(str(outside), folder) is None
    assert safe_cover_path(str(folder / f"{FILE_PREFIX}9.png"), folder) is None  # missing
    assert safe_cover_path(str(folder / ".." / outside.name), folder) is None
    assert safe_cover_path(str(folder / f"{FILE_PREFIX}1.jpg"), folder) is None
    assert safe_cover_path("", folder) is None


def make_writer(tmp_path: Path):
    sent: list[str] = []
    return PanelCoverWriter(sent.append, tmp_path / "cache"), sent


def test_a_new_cover_is_written_and_its_path_is_sent(tmp_path: Path) -> None:
    writer, sent = make_writer(tmp_path)
    writer.on_event(CoverChanged(data_url(png_bytes())))
    assert len(sent) == 1
    assert safe_cover_path(sent[0], tmp_path / "cache") is not None


def test_the_next_cover_replaces_the_old_file(tmp_path: Path) -> None:
    writer, sent = make_writer(tmp_path)
    writer.update(data_url(png_bytes(color=(1, 2, 3))))
    writer.update(data_url(png_bytes(color=(9, 8, 7))))
    assert sent[0] != sent[1]  # a new name, so Qt cannot show a cached picture
    files = sorted(p.name for p in (tmp_path / "cache").glob("*.png"))
    assert files == [Path(sent[1]).name]


def test_no_cover_or_a_broken_one_sends_an_empty_path_and_cleans_up(tmp_path: Path) -> None:
    writer, sent = make_writer(tmp_path)
    writer.update(data_url(png_bytes()))
    writer.update(None)
    writer.update(data_url(b"garbage"))
    assert sent[1:] == ["", ""]
    assert list((tmp_path / "cache").glob("*.png")) == []


def test_the_same_cover_twice_is_not_sent_twice(tmp_path: Path) -> None:
    writer, sent = make_writer(tmp_path)
    url = data_url(png_bytes())
    writer.update(url)
    writer.update(url)
    assert len(sent) == 1


def test_other_events_are_ignored_and_close_removes_the_file(tmp_path: Path) -> None:
    writer, sent = make_writer(tmp_path)
    writer.on_event("something else")
    assert sent == []
    writer.update(data_url(png_bytes()))
    writer.close()
    assert list((tmp_path / "cache").glob("*.png")) == []
