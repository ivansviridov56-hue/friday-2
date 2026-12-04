"""The island side of the "lyric" stdin line."""

from __future__ import annotations

import base64

import pytest

from friday.island_lyrics_wire import MAX_LYRIC_PAYLOAD, parse_lyric_line
from friday.island_process import MAX_LYRIC_CHARS, _b64_or_dash


def b64(text: str) -> str:
    return base64.b64encode(text.encode("utf-8")).decode("ascii")


def test_both_lines() -> None:
    arg = f"3 {b64('первая строка')} {b64('вторая')}"
    assert parse_lyric_line(arg) == (3, "первая строка", "вторая")


def test_dash_means_empty() -> None:
    assert parse_lyric_line("-1 - -") == (-1, "", "")


def test_longest_line_the_parent_can_send_fits() -> None:
    text = "ж" * MAX_LYRIC_CHARS
    arg = f"0 {_b64_or_dash(text)} {_b64_or_dash(text)}"
    assert parse_lyric_line(arg) == (0, text, text)


@pytest.mark.parametrize(
    "arg",
    [
        "",
        "1",
        "1 -",
        "1 - - -",
        "x - -",
        "1.5 - -",
        "1 !!!! -",
        "1 - abc",
        f"1 {base64.b64encode(bytes([255, 254])).decode('ascii')} -",
        "1 " + "A" * (MAX_LYRIC_PAYLOAD + 4) + " -",
    ],
)
def test_bad_lines_are_refused(arg: str) -> None:
    assert parse_lyric_line(arg) is None
