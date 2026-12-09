"""Tests for memory_tool and music_tool adapters."""

from __future__ import annotations

from pathlib import Path

from friday.artist_search import Artist, ArtistResult
from friday.memory_store import MemoryStore
from friday.memory_tool import make_memory_tools
from friday.music_search import SearchResult, SearchStatus, Track
from friday.music_tool import make_music_tools
from friday.track_launcher import LaunchResult, LaunchStatus
from friday.wave_card_launcher import CardResult, CardStatus
from friday.wave_launcher import WaveStatus
from friday.wave_mood import MoodStatus


def test_memory_tools_add_duplicate_forget_and_guard_generic(tmp_path: Path) -> None:
    store = MemoryStore(tmp_path / "facts.json")
    cleared: list[bool] = []
    remember, forget = make_memory_tools(store, on_forgotten=lambda: cleared.append(True))

    assert remember.handler({"fact": ""}) == "Что именно запомнить?"
    assert "Факт сохранён" in remember.handler({"fact": "Кот Барсик"})
    assert "уже есть в памяти" in remember.handler({"fact": "Кот Барсик"})
    assert store.facts() == ["Кот Барсик"]

    assert "Уточни" in forget.handler({"query": "все"})
    assert "Уточни" in forget.handler({"query": "я"})
    assert store.facts() == ["Кот Барсик"]
    assert cleared == []

    assert forget.handler({"query": "пес"}) == "Не нашла такого в памяти."
    assert cleared == []

    res = forget.handler({"query": "Барсик"})
    assert "Удалено" in res and "Барсик" in res
    assert store.facts() == []
    assert cleared == [True]


class _FakeController:
    def pause(self) -> str:
        return "Пауза"

    def play(self) -> str:
        return "Продолжаю"

    def skip_next(self) -> str:
        return "Следующий трек"

    def skip_previous(self) -> str:
        return "Предыдущий трек"

    def now_playing(self) -> str:
        return "Сейчас играет: Кино — Кукушка"


class _FakeTrackSearch:
    def find(self, query: str) -> SearchResult:
        if query == "missing":
            return SearchResult(SearchStatus.NOT_FOUND, None)
        return SearchResult(
            SearchStatus.FOUND,
            Track("1", "10", "Кукушка", "Кино"),
        )


class _FakeArtistSearch:
    def find(self, query: str) -> ArtistResult:
        if query == "missing":
            return ArtistResult(SearchStatus.NOT_FOUND, None)
        return ArtistResult(
            SearchStatus.FOUND,
            Artist("1", "Кино"),
        )


class _FakeLauncher:
    def __init__(self, status: LaunchStatus = LaunchStatus.STARTED) -> None:
        self.calls: list[tuple[str, str]] = []
        self._status = status

    def launch(self, link: str, title: str) -> LaunchResult:
        self.calls.append((link, title))
        return LaunchResult(self._status)


class _FakeWave:
    def launch(self) -> WaveStatus:
        return WaveStatus.STARTED


class _FakeMood:
    def launch(self, mood: str) -> MoodStatus:
        return MoodStatus.STARTED


class _FakeCard:
    def launch(self, query: str) -> CardResult:
        return CardResult(CardStatus.STARTED, "Рок")


def test_music_tools_control_and_play_modes() -> None:
    track_launcher = _FakeLauncher()
    artist_launcher = _FakeLauncher()
    control, play = make_music_tools(
        controller=_FakeController(),
        track_search=_FakeTrackSearch(),
        track_launcher=track_launcher,
        artist_search=_FakeArtistSearch(),
        artist_launcher=artist_launcher,
        wave_launcher=_FakeWave(),
        mood_launcher=_FakeMood(),
        card_launcher=_FakeCard(),
    )

    assert control.handler({"action": "pause"}) == "Пауза"
    assert control.handler({"action": "now_playing"}) == "Сейчас играет: Кино — Кукушка"
    assert "Неизвестное действие" in control.handler({"action": "unknown"})

    assert play.handler({"mode": "wave"}) == "Включаю Мою волну."
    assert play.handler({"mode": "wave_mood", "mood": "sad"}) == "Включаю Мою волну, настроение: грустное."
    assert "Укажи настроение" in play.handler({"mode": "wave_mood", "mood": "bad"})
    assert play.handler({"mode": "wave_card", "query": "рок"}) == "Включаю волну: Рок."

    res_track = play.handler({"mode": "track", "query": "Кукушка"})
    assert "Включаю" in res_track and "Кукушка" in res_track
    assert track_launcher.calls == [("yandexmusic://album/10/track/1", "Кукушка")]

    res_artist = play.handler({"mode": "artist", "query": "Кино"})
    assert res_artist == "Включаю Кино."
    assert artist_launcher.calls == [("yandexmusic://artist/1", "Кино")]

    assert play.handler({"mode": "track", "query": "missing"}) == "Не нашла такой вариант."
