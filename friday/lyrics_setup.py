"""Builds the lyrics publisher for the app; None while lyrics are switched off."""

from __future__ import annotations

from collections.abc import Mapping

from friday.lyrics_music_source import SmtcMusicSource
from friday.lyrics_publisher import LyricsPublisher
from friday.lyrics_source import LyricsSource
from friday.lyrics_view import mode_or_default
from friday.ui_events import UiEventBus


def make_lyrics_publisher(
    bus: UiEventBus, env: Mapping[str, str]
) -> LyricsPublisher | None:
    """While off nothing is created, so no track is ever looked up."""
    # starting value until the setting exists (stage 43e-4)
    if mode_or_default(env.get("FRIDAY_ISLAND_LYRICS")) == "off":
        return None
    return LyricsPublisher(bus, SmtcMusicSource(), LyricsSource(env.get("YM_TOKEN")))
