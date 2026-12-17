"""Desktop turn diagnostics. Transcript logging requires explicit opt-in."""
from __future__ import annotations

import logging
import os

from friday.assistant import Turn

log = logging.getLogger(__name__)


def log_turn(turn: Turn | None) -> None:
    """Keep local, failed and remote turns distinguishable without quoting them."""
    if turn is None:
        return
    verbose = os.getenv("LOG_DIALOGUE") == "1"
    if verbose:
        log.info("Вы: %s", turn.heard)
    if turn.local_reply is not None:
        log.info("turn: local command")
        answer = turn.local_reply
    elif turn.reply is None:
        log.info("turn: provider unavailable")
        return
    else:
        log.info("turn: provider=%s latency_ms=%d", turn.reply.provider, turn.reply.latency_ms)
        answer = turn.reply.text
    if verbose:
        log.info("Пятница: %s", answer)
