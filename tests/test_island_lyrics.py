"""Size, visibility and row positions of the island while lyrics are shown."""

from __future__ import annotations

import pytest

from friday.island_lyrics import (
    LYRIC_EYE_SCALE,
    LYRIC_MAX_W,
    LYRIC_TEXT_LEFT,
    LYRIC_TEXT_RIGHT,
    LYRIC_WRAP_W,
    MIN_W,
    IslandLyrics,
)
from friday.island_model import CAP_H, CAP_W, PAD_V

LINE = 17.0
CHAR = 7.0


def measure(text: str) -> tuple[float, float]:
    width = CHAR * len(text)
    rows = int(width // LYRIC_WRAP_W) + 1
    return min(width, float(LYRIC_WRAP_W)), LINE * rows


def make(mode: str = "one") -> IslandLyrics:
    lyrics = IslandLyrics(measure, LINE)
    lyrics.set_mode(mode)
    return lyrics


def run(lyrics: IslandLyrics, seconds: float = 3.0, idle: bool = True) -> None:
    for _ in range(int(seconds / 0.02)):
        lyrics.tick(0.02, idle)


def side() -> float:
    return LYRIC_TEXT_LEFT + LYRIC_TEXT_RIGHT


def test_collapsed_size_matches_the_island() -> None:
    assert MIN_W == CAP_W
    lyrics = make()
    assert lyrics.blend == 0.0
    assert lyrics.body_w(CAP_W) == CAP_W
    assert lyrics.body_h(CAP_H) == CAP_H
    assert lyrics.icon_scale == 1.0
    assert lyrics.text_alpha == 0.0
    assert not lyrics.active


def test_off_mode_shows_nothing() -> None:
    lyrics = make("off")
    lyrics.set_frame(0, "x" * 40, "y")
    run(lyrics)
    assert lyrics.blend == 0.0
    assert lyrics.rows == ()


def test_width_follows_the_line() -> None:
    lyrics = make()
    lyrics.set_frame(0, "x" * 40, "")
    run(lyrics)
    assert lyrics.blend == 1.0
    assert lyrics.body_w(CAP_W) == pytest.approx(40 * CHAR + side(), abs=3)
    assert lyrics.icon_scale == pytest.approx(LYRIC_EYE_SCALE)
    assert lyrics.text_alpha == 1.0
    lyrics.set_frame(1, "x" * 20, "")
    run(lyrics)
    assert lyrics.body_w(CAP_W) == pytest.approx(20 * CHAR + side(), abs=3)


def test_width_is_limited_and_a_long_line_takes_two_rows() -> None:
    lyrics = make()
    lyrics.set_frame(0, "x" * 200, "")
    run(lyrics)
    assert lyrics.body_w(CAP_W) == LYRIC_MAX_W
    assert lyrics.content_h == pytest.approx(2 * LINE)
    assert lyrics.body_h(CAP_H) == pytest.approx(2 * LINE + 2 * PAD_V)


def test_two_mode_takes_the_wider_line_and_stacks_rows() -> None:
    lyrics = make("two")
    lyrics.set_frame(0, "x" * 100, "y" * 30)
    run(lyrics)
    current, following = lyrics.rows
    assert current.y == pytest.approx(0.0)
    assert following.y == pytest.approx(2 * LINE)  # below a wrapped current line
    assert following.alpha < current.alpha
    assert lyrics.content_h == pytest.approx(3 * LINE)


@pytest.mark.parametrize("mode", ["one", "two"])
def test_hidden_while_not_idle_and_returns(mode: str) -> None:
    lyrics = make(mode)
    lyrics.set_frame(0, "x" * 30, "y")
    run(lyrics)
    run(lyrics, idle=False)
    assert lyrics.blend == 0.0
    assert not lyrics.active
    run(lyrics)
    assert lyrics.blend == 1.0


def test_appears_gradually_with_the_final_width() -> None:
    lyrics = make()
    lyrics.set_frame(0, "x" * 40, "")
    lyrics.tick(0.1, True)
    assert 0.0 < lyrics.blend < 1.0
    assert lyrics.active
    assert CAP_W < lyrics.body_w(CAP_W) < 40 * CHAR + side()


def test_empty_frame_collapses_without_shrinking_first() -> None:
    lyrics = make()
    lyrics.set_frame(0, "x" * 40, "")
    run(lyrics)
    full = lyrics.body_w(CAP_W)
    lyrics.set_frame(-1, "", "")
    lyrics.tick(0.02, True)
    assert lyrics.body_w(CAP_W) == pytest.approx(full)
    run(lyrics)
    assert lyrics.blend == 0.0


def test_bad_line_height_is_refused() -> None:
    with pytest.raises(ValueError):
        IslandLyrics(measure, 0.0)
