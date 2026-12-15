"""Music tools exposing playback control and search/launch to the LLM."""

from __future__ import annotations

import logging
from typing import Any

from friday.artist_handler import ArtistSearcher
from friday.llm_tools import ToolSpec
from friday.music_handler import MusicActions
from friday.music_search import SearchStatus
from friday.play_handler import Launcher, Searcher
from friday.track_launcher import LaunchStatus
from friday.wave_card_handler import CardStarter
from friday.wave_card_launcher import CardStatus
from friday.wave_handler import WaveStarter
from friday.wave_launcher import WaveStatus
from friday.wave_mood import MOOD_NAMES, MoodStatus
from friday.wave_mood_handler import MoodStarter

log = logging.getLogger(__name__)

_SEARCH_NOT_FOUND = {
    SearchStatus.NOT_FOUND: "Не нашла такой вариант.",
    SearchStatus.NO_TOKEN: "Для поиска нужен токен Яндекс Музыки.",
    SearchStatus.ERROR: "Поиск сейчас не работает.",
}
_LAUNCH_ERRORS = {
    LaunchStatus.ALREADY_PLAYING: "Это уже играет.",
    LaunchStatus.NO_PANEL: "Не вижу страницу в Яндекс Музыке.",
    LaunchStatus.WRONG_TRACK: "Открылся другой результат, не стала включать.",
    LaunchStatus.NOT_CONFIRMED: "Нажала, но музыка не заиграла.",
    LaunchStatus.ERROR: "Не получилось запустить музыку.",
}
_WAVE_STATUS = {
    WaveStatus.STARTED: "Включаю Мою волну.",
    WaveStatus.ALREADY_PLAYING: "Музыка уже играет.",
    WaveStatus.NO_PLAYER: "Не вижу плеер Моей волны. Открой Мою волну в приложении.",
    WaveStatus.NOT_CONFIRMED: "Нажала, но Моя волна не заиграла.",
}
_MOOD_STATUS = {
    MoodStatus.ALREADY_SET: "Эта волна уже играет.",
    MoodStatus.NO_WINDOW: "Не вижу окно Яндекс Музыки.",
    MoodStatus.NO_PANEL: "Не нашла настройки Моей волны. Открой Мою волну в приложении.",
    MoodStatus.NOT_CONFIRMED: "Нажала, но волна не заиграла.",
}
_CARD_STATUS = {
    CardStatus.NO_WINDOW: "Не вижу окно Яндекс Музыки.",
    CardStatus.NO_CARDS: "Не вижу карточки волн. Открой Мою волну в приложении.",
    CardStatus.NO_MATCH: "Не нашла такую волну среди карточек.",
    CardStatus.NOT_CONFIRMED: "Нажала, но волна не заиграла.",
}


def make_music_tools(
    *,
    controller: MusicActions,
    track_search: Searcher,
    track_launcher: Launcher,
    artist_search: ArtistSearcher,
    artist_launcher: Launcher,
    wave_launcher: WaveStarter,
    mood_launcher: MoodStarter,
    card_launcher: CardStarter | None = None,
) -> tuple[ToolSpec, ToolSpec]:
    """Create `control_music` and `play_music` tools."""

    def control(args: dict[str, Any]) -> str:
        action = str(args.get("action") or "").strip().lower()
        mapping = {
            "pause": controller.pause,
            "play": controller.play,
            "next": controller.skip_next,
            "previous": controller.skip_previous,
            "now_playing": controller.now_playing,
        }
        fn = mapping.get(action)
        if fn is None:
            return "Неизвестное действие для музыки. Доступно: pause, play, next, previous, now_playing."
        try:
            return str(fn())
        except Exception as exc:
            log.warning("music_tool control(%s) failed: %s", action, type(exc).__name__)
            return "Не получилось управлять воспроизведением."

    def play(args: dict[str, Any]) -> str:
        mode = str(args.get("mode") or "track").strip().lower()
        query = " ".join(str(args.get("query") or "").split())
        mood = str(args.get("mood") or "").strip().lower()
        try:
            if mode == "wave":
                return _WAVE_STATUS.get(wave_launcher.launch(), "Не получилось включить Мою волну.")
            if mode == "wave_mood":
                if mood not in MOOD_NAMES:
                    return "Укажи настроение: active, fun, calm или sad."
                status = mood_launcher.launch(mood)
                if status is MoodStatus.STARTED:
                    return f"Включаю Мою волну, настроение: {MOOD_NAMES[mood].lower()}."
                return _MOOD_STATUS.get(status, "Не получилось включить Мою волну с настроением.")
            if mode == "wave_card":
                if card_launcher is None or not query:
                    return "Уточни название подборки волн."
                res = card_launcher.launch(query)
                if res.status is CardStatus.STARTED and res.title:
                    return f"Включаю волну: {res.title}."
                return _CARD_STATUS.get(res.status, "Не получилось включить эту волну.")
            if mode == "artist":
                if not query:
                    return "Уточни имя исполнителя."
                found = artist_search.find(query)
                if found.status is not SearchStatus.FOUND or found.artist is None:
                    return _SEARCH_NOT_FOUND.get(found.status, "Не нашла исполнителя.")
                launched = artist_launcher.launch(found.artist.link, found.artist.name)
                if launched.status is LaunchStatus.STARTED:
                    return f"Включаю {found.artist.name}."
                return _LAUNCH_ERRORS.get(launched.status, "Не получилось запустить исполнителя.")
            if mode == "track":
                if not query:
                    return "Уточни название трека."
                found = track_search.find(query)
                if found.status is not SearchStatus.FOUND or found.track is None:
                    return _SEARCH_NOT_FOUND.get(found.status, "Не нашла такой трек.")
                launched = track_launcher.launch(found.track.link, found.track.title)
                if launched.status is LaunchStatus.STARTED:
                    return f"Включаю {found.track.display_name}."
                return _LAUNCH_ERRORS.get(launched.status, "Не получилось запустить трек.")
            return "Неизвестный режим mode. Используй track, artist, wave, wave_mood или wave_card."
        except Exception as exc:
            log.warning("music_tool play(%s) failed: %s", mode, type(exc).__name__)
            return "Что-то пошло не так с музыкой."

    control_spec = ToolSpec(
        name="control_music",
        description=(
            "Control playback in an already open Yandex Music session (pause, play, next, previous, now_playing). If Yandex Music is closed, use play_music instead."
        ),
        parameters={
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["pause", "play", "next", "previous", "now_playing"],
                    "description": "Playback action or now_playing query.",
                },
            },
            "required": ["action"],
        },
        handler=control,
    )

    play_spec = ToolSpec(
        name="play_music",
        description=(
            "Search and start a track, artist, My Wave, or mood wave in Yandex Music. Opens Yandex Music automatically if the app is currently closed. Call it only when the user explicitly asks to play or turn on music; never start playback just because the user asks to name, recommend or discuss songs or artists."
        ),
        parameters={
            "type": "object",
            "properties": {
                "mode": {
                    "type": "string",
                    "enum": ["track", "artist", "wave", "wave_mood", "wave_card"],
                    "description": "What to play.",
                },
                "query": {
                    "type": "string",
                    "description": "Track title (optional artist), artist name, or wave card title.",
                },
                "mood": {
                    "type": "string",
                    "enum": ["active", "fun", "calm", "sad"],
                    "description": "Mood for mode='wave_mood'.",
                },
            },
            "required": ["mode"],
        },
        handler=play,
    )
    return control_spec, play_spec
