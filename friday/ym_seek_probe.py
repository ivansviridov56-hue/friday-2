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
from friday.seek_check import (
    POLL_SECONDS,
    POLL_STEP,
    SeekResult,
    judge_samples,
    seek_target,
)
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
    started = time.monotonic()
    samples: list[tuple[float, float]] = []
    while time.monotonic() - started < POLL_SECONDS:
        await asyncio.sleep(POLL_STEP)
        after, _duration, playing = _position(session)
        samples.append((time.monotonic() - started, after))
    for elapsed, after in samples[:: int(1 / POLL_STEP)]:
        log.info("  %.2f s after the request: position %.1f s", elapsed, after)
    result, delay = judge_samples(target, samples, sent, playing)
    log.info("the request went through: %s", sent)
    if delay is not None:
        log.info("the new position showed up %.2f s after the request", delay)
    log.info("RESULT: %s (did the music jump too? tell Claude)", result.value)
    return result


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    asyncio.run(main())
