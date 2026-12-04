"""Synced lyrics (LRC) of one track from Yandex Music.

Needs a token (YM_TOKEN). The track is found by artist and title and checked
against the result, so a wrong song never gets its lyrics shown. Lyrics live
in memory only: they are never written to disk or to the log.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from enum import Enum
from typing import Any, Iterable

from friday.lyrics_lrc import LyricLine, parse_lrc
from friday.music_search import ClientFactory

logger = logging.getLogger(__name__)

_NOT_FOUND_ERROR = "NotFoundError"  # raised by the library for a track without lyrics


class LyricsStatus(Enum):
    FOUND = "found"
    NO_LYRICS = "no_lyrics"  # no lyrics, or only plain text without time codes
    NO_TOKEN = "no_token"
    ERROR = "error"


@dataclass(frozen=True)
class LyricsResult:
    status: LyricsStatus
    lines: tuple[LyricLine, ...] = ()


def _default_factory(token: str) -> Any:
    from yandex_music import Client

    return Client(token).init()


def _norm(text: str) -> str:
    text = text.lower().replace("ё", "е")
    return " ".join(re.sub(r"[^\w\s]", " ", text).split())


def _matches(raw: Any, title: str, artist: str) -> bool:
    wanted_title = _norm(title)
    raw_title = str(getattr(raw, "title", "") or "")
    version = str(getattr(raw, "version", "") or "")
    titles = {_norm(raw_title), _norm(f"{raw_title} {version}")}
    if wanted_title not in titles:
        return False
    wanted_artist = _norm(artist)
    if not wanted_artist:
        return True
    names = [
        _norm(str(getattr(a, "name", "") or ""))
        for a in (getattr(raw, "artists", None) or [])
    ]
    return any(name and name in wanted_artist for name in names)


def _pick(raw_tracks: Iterable[Any], title: str, artist: str) -> Any | None:
    for raw in raw_tracks:
        if _matches(raw, title, artist):
            return raw
    return None


class LyricsSource:
    def __init__(
        self, token: str | None, client_factory: ClientFactory | None = None
    ) -> None:
        self._token = (token or "").strip()
        self._factory = client_factory or _default_factory
        self._client: Any = None

    def find(self, title: str, artist: str = "") -> LyricsResult:
        """Blocking network call: run it in a background thread."""
        title = " ".join(title.split())
        artist = " ".join(artist.split())
        if not title:
            return LyricsResult(LyricsStatus.NO_LYRICS)
        if not self._token:
            return LyricsResult(LyricsStatus.NO_TOKEN)
        try:
            if self._client is None:
                self._client = self._factory(self._token)
            response = self._client.search(f"{artist} {title}".strip(), type_="track")
            results = getattr(getattr(response, "tracks", None), "results", None) or []
            raw = _pick(results, title, artist)
            if raw is None:
                return LyricsResult(LyricsStatus.NO_LYRICS)
            lyrics = raw.get_lyrics("LRC")
            text = lyrics.fetch_lyrics() if lyrics else ""
        except Exception as error:
            if type(error).__name__ == _NOT_FOUND_ERROR:
                return LyricsResult(LyricsStatus.NO_LYRICS)
            # Only the type: the message of a network error could carry request details.
            logger.warning("lyrics lookup failed: %s", type(error).__name__)
            return LyricsResult(LyricsStatus.ERROR)
        lines = tuple(parse_lrc(text or ""))
        if not lines:
            return LyricsResult(LyricsStatus.NO_LYRICS)
        logger.info("lyrics found: %d lines", len(lines))
        return LyricsResult(LyricsStatus.FOUND, lines)
