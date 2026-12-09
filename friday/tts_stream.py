"""Streaming text-to-speech playback: synthesize upcoming chunks while speaking."""

from __future__ import annotations

import logging
import queue
import threading
from collections.abc import Callable, Iterable, Iterator
from concurrent.futures import Future, ThreadPoolExecutor

from friday.audio_duration import audio_seconds
from friday.tts import (
    CHUNK_MAX,
    FIRST_CHUNK_MAX,
    MAX_PARALLEL,
    TtsSettings,
    clean_for_speech,
    split_for_speech,
    synthesize_with_fallback,
)
from friday.tts_fallback import synthesize_local

log = logging.getLogger(__name__)


def _render_chunk(
    chunk: str,
    settings: TtsSettings,
    engine: Callable[[str], bytes] | None,
    communicate,
    local: Callable[[str], bytes] | None,
) -> bytes:
    if engine is not None:
        return engine(chunk)
    import asyncio

    return asyncio.run(
        synthesize_with_fallback(chunk, settings, communicate, local)
    )


def _iter_subchunks(sentences: Iterable[str]) -> Iterator[str]:
    first = True
    for sentence in sentences:
        cleaned = clean_for_speech(sentence)
        if not cleaned:
            continue
        first_max = FIRST_CHUNK_MAX if first else CHUNK_MAX
        for piece in split_for_speech(cleaned, first_max=first_max, max_len=CHUNK_MAX):
            yield piece
            first = False


def speak_stream(
    sentences: Iterable[str],
    play: Callable[[bytes], object],
    settings: TtsSettings = TtsSettings(),
    *,
    communicate=None,
    local: Callable[[str], bytes] | None = synthesize_local,
    engine: Callable[[str], bytes] | None = None,
    on_chunk: Callable[[str, float], None] | None = None,
    max_parallel: int = MAX_PARALLEL,
) -> int:
    """Speak streamed sentences with bounded lookahead synthesis. Returns chunks played."""
    pending: queue.Queue[tuple[str, Future[bytes]] | None] = queue.Queue(
        maxsize=max(1, max_parallel)
    )
    played = 0

    with ThreadPoolExecutor(max_workers=max(1, max_parallel), thread_name_prefix="tts-stream") as pool:
        def produce() -> None:
            try:
                for piece in _iter_subchunks(sentences):
                    fut = pool.submit(_render_chunk, piece, settings, engine, communicate, local)
                    pending.put((piece, fut))
            except Exception:
                log.exception("tts stream producer failed")
            finally:
                pending.put(None)

        producer = threading.Thread(target=produce, name="tts-stream-feeder", daemon=True)
        producer.start()
        try:
            while True:
                item = pending.get()
                if item is None:
                    break
                piece, fut = item
                try:
                    audio = fut.result()
                except Exception as exc:
                    log.warning("tts failed (%d chars): %s", len(piece), type(exc).__name__)
                    continue
                if on_chunk is not None:
                    try:
                        on_chunk(piece, audio_seconds(audio, piece))
                    except Exception:
                        log.exception("on_chunk failed")
                play(audio)
                played += 1
        finally:
            producer.join(timeout=2.0)
    return played
