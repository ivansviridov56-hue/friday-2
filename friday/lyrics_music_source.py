"""Reads the Yandex Music session for the lyrics publisher. Live-checked, no unit tests."""

from __future__ import annotations

import asyncio

from friday.lyrics_publisher import MusicSample
from friday.music import YM_APP_IDS
from friday.smtc import list_sessions


async def _sample() -> MusicSample | None:
    for session in await list_sessions():
        if session.app_id.lower().strip() not in YM_APP_IDS:
            continue
        info = await session.now_playing()
        if not info.title:
            return None
        return MusicSample(info.title, info.artist, session.timeline())
    return None


class SmtcMusicSource:
    def sample(self) -> MusicSample | None:
        return asyncio.run(_sample())
