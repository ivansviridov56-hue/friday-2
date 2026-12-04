"""The lyrics publisher is built only when lyrics are switched on."""

from __future__ import annotations

import pytest

from friday.lyrics_publisher import LyricsPublisher
from friday.lyrics_setup import make_lyrics_publisher
from friday.ui_events import UiEventBus


@pytest.mark.parametrize(
    "env", [{}, {"FRIDAY_ISLAND_LYRICS": "off"}, {"FRIDAY_ISLAND_LYRICS": "x"}]
)
def test_off_builds_nothing(env: dict[str, str]) -> None:
    assert make_lyrics_publisher(UiEventBus(), env) is None


@pytest.mark.parametrize("mode", ["one", "two"])
def test_on_builds_a_publisher_without_starting_it(mode: str) -> None:
    env = {"FRIDAY_ISLAND_LYRICS": mode}
    assert isinstance(make_lyrics_publisher(UiEventBus(), env), LyricsPublisher)
