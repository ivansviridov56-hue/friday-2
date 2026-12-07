"""Switch parts of the app off for tracking down a slowdown (a debugging aid).

Run: FRIDAY_OFF=island python -m friday.voice   (PowerShell: $env:FRIDAY_OFF="island")
Several parts are separated by commas: FRIDAY_OFF=island,pollers
  island     the island process and everything that feeds it (music, covers, lyrics, notices)
  music      only the feeders of the island: track, player, lyrics, cover, notices, audio
             (the island process itself keeps running)
  lyrics     (inside music) only the lyrics feeder
  track      (inside music) track publisher, player buttons / seek and the panel cover
  notif      (inside music) only the Windows notifications feeder
  audio      (inside music) only the Yandex Music audio capture (edge / dancing eyes)
  assistant  the voice assistant thread (models, microphone, speech)
  pollers    the accent, wallpaper and keyboard-state polling threads
Not set: nothing is switched off. The window and the tray always run.
"""

from __future__ import annotations

import logging
import os
from collections.abc import Mapping

log = logging.getLogger(__name__)

ENV_NAME = "FRIDAY_OFF"
KNOWN = frozenset({"island", "music", "lyrics", "track", "notif", "audio", "assistant", "pollers"})


def parse_off(value: str | None) -> frozenset[str]:
    """The names listed in the variable (lower case, spaces ignored). Unknown names are kept."""
    names = (part.strip().lower() for part in (value or "").split(","))
    return frozenset(name for name in names if name)


def switched_off(environ: Mapping[str, str] | None = None) -> frozenset[str]:
    """The parts that are switched off now; unknown names are reported once and ignored."""
    env = os.environ if environ is None else environ
    names = parse_off(env.get(ENV_NAME))
    unknown = names - KNOWN
    if unknown:
        log.warning("%s: unknown names %s (known: %s)", ENV_NAME, sorted(unknown), sorted(KNOWN))
    return names & KNOWN
