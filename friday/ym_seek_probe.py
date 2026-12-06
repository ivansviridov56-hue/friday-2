"""Probe for stage 44e-3: does Yandex Music accept seeking through the Windows media session?

Run: python -m friday.ym_seek_probe
Open Yandex Music and play a track longer than about a minute and a half. The probe
jumps 30 seconds (forward, or back near the end), waits a moment and reads the position
again. Listen: the music should jump too. Nothing is saved to disk.
"""

from __future__ import annotations

import asyncio
import logging
import time

from friday.music import YM_APP_IDS
from friday.seek_check import SETTLE_SECONDS, SeekResult, judge, seek_target
from friday.smtc import SmtcSession, list_sessions
from friday.track_position import current_position

log = logging.getLogger(__name__)


def _position(session: SmtcSession) -> tuple[float, float, bool]:
    snap = session.timeline()
    return current_position(snap, time.time()), snap.duration, snap.playing


async def _find() -> SmtcSession | None:
    for session in await list_sessions():
        if session.app_id.lower().strip() in YM_APP_IDS:
            return session
    return None


async def main() -> SeekResult:
    session = await _find()
    if session is None:
        log.info("Yandex Music is not found: start it and play a track")
        return SeekResult.UNKNOWN
    position, duration, playing = _position(session)
    log.info("the player says it accepts seeking: %s", session.can_seek())
    log.info("playing: %s, position %.1f s of %.1f s", playing, position, duration)
    target = seek_target(position, duration)
    if target is None:
        log.info("the track is too short or its length is unknown, try a longer one")
        return SeekResult.UNKNOWN
    log.info("asking for %.1f s ...", target)
    sent = await session.seek(target)
    await asyncio.sleep(SETTLE_SECONDS)
    after, _duration, playing = _position(session)
    result = judge(target, after, sent, playing)
    log.info("the request went through: %s, position now %.1f s", sent, after)
    log.info("RESULT: %s (did the music jump too? tell Claude)", result.value)
    return result


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    asyncio.run(main())
