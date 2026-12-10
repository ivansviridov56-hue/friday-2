"""Deterministic full-system stress tests: Brain + Tools + Streaming + TTS + Island + Weather."""

from __future__ import annotations

import concurrent.futures
import math
import time
from pathlib import Path

import numpy as np
import requests

from friday.assistant import Assistant
from friday.command_chain import build_command_chain, describe_capabilities
from friday.history import ConversationHistory
from friday.island_bridge import IslandBridge
from friday.island_model import IslandModel
from friday.llm import Endpoint, LLMClient
from friday.llm_stream import SentenceAccumulator
from friday.memory_handler import make_memory_handler
from friday.memory_store import MemoryStore
from friday.memory_tool import make_memory_tools
from friday.music_handler import make_music_handler
from friday.music_search import SearchResult, SearchStatus, Track
from friday.music_tool import make_music_tools
from friday.persona import build_system_prompt
from friday.track_launcher import LaunchResult, LaunchStatus
from friday.tts_numbers import safe_normalize_for_speech
from friday.tts_stream import speak_stream
from friday.ui_bridge import UiBridge
from friday.ui_events import (
    AssistantReplyChunk,
    InputIndicatorTriggered,
    LyricsFrameChanged,
    MessageAdded,
    SpeechChunkStarted,
    State,
    StateChanged,
    SystemAudioSilentChanged,
    TrackChanged,
    UiEventBus,
    VolumeIndicatorTriggered,
    WinNotificationArrived,
)
from friday.wave_card_launcher import CardResult, CardStatus
from friday.wave_launcher import WaveStatus
from friday.wave_mood import MoodStatus
from friday.weather_client import WeatherClient
from friday.weather_handler import make_weather_handler
from friday.weather_tool import make_weather_tool

ENV = {
    "CLOUDFLARE_ACCOUNT_ID": "acc",
    "CLOUDFLARE_API_TOKEN": "tok",
    "OPENROUTER_API_KEY": "or",
}


class _StressHttpResp:
    def __init__(self, status: int, payload: dict | None = None, lines: list[str | bytes] | None = None) -> None:
        self.status_code = status
        self._payload = payload or {}
        self._lines = lines
        self.headers = (
            {"Content-Type": "text/event-stream"}
            if lines is not None
            else {"Content-Type": "application/json"}
        )

    def json(self) -> dict:
        return self._payload

    def iter_lines(self):
        return iter(self._lines or ())

    def close(self) -> None:
        pass


class _NoopTimer:
    def __init__(self, _delay, _fn) -> None:
        self.daemon = False

    def start(self) -> None:
        pass

    def cancel(self) -> None:
        pass


class _StressMusic:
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


def _fake_weather_client(tmp_path: Path) -> WeatherClient:
    def get_json(url: str, params: dict, _timeout: float) -> dict:
        if "geocoding" in url:
            name = params.get("name", "Москва")
            if name == "Несуществующий":
                return {"results": []}
            return {"results": [{"name": name, "latitude": 55.75, "longitude": 37.61, "timezone": "Europe/Moscow"}]}
        return {
            "current": {"temperature_2m": -2.0, "apparent_temperature": -5.0, "weather_code": 3, "wind_speed_10m": 3.0},
            "daily": {
                "time": [f"2026-12-{9 + i:02d}" for i in range(8)],
                "weather_code": [3, 61, 0, 0, 2, 0, 0, 0],
                "temperature_2m_min": [-4, -3, -2, -1, 0, -1, -2, -2],
                "temperature_2m_max": [0, 2, 1, 2, 3, 2, 1, 1],
                "precipitation_probability_max": [20, 85, 10, 10, 20, 10, 10, 10],
                "wind_speed_10m_max": [4, 5, 3, 3, 4, 3, 3, 3],
            },
        }

    return WeatherClient(get_json=get_json, geo_cache_path=tmp_path / "geo.json", retry_delay_s=0.0)


def test_full_pipeline_100_turn_gauntlet_under_failures_and_tools(tmp_path: Path) -> None:
    bus = UiEventBus()
    js_scripts: list[str] = []
    ui_bridge = UiBridge(js_scripts.append)
    ui_bridge.mark_ready()
    bus.subscribe(ui_bridge.on_event)

    island_model = IslandModel(measure=lambda t: (len(t) * 7.0, 20.0), line_height=20.0)

    class _ModelAdapter:
        def __getattr__(self, name):
            fn = getattr(island_model, name, None)
            if callable(fn):
                return fn
            return lambda *_a, **_kw: None

        def start_reveal(self, text: str) -> None:
            island_model.start_reveal(text)

        def update_reveal_text(self, text: str) -> None:
            island_model.update_reveal_text(text)

        def reveal_chunk(self, s: int, e: int, sec: float) -> None:
            island_model.reveal_chunk(s, e, sec, 10.0)

        def finish_reveal(self) -> None:
            island_model.finish_reveal()

        def show_text(self, text: str) -> None:
            island_model.show_text(text)

        def clear_text(self) -> None:
            island_model.clear_text()

        def set_state(self, s: str) -> None:
            island_model.set_state(s)

    IslandBridge(bus, _ModelAdapter(), timer_factory=_NoopTimer).start()

    memory = MemoryStore(tmp_path / "facts.json")
    history = ConversationHistory(max_exchanges=8, max_chars=2500)
    weather = _fake_weather_client(tmp_path)

    class _FakeStt:
        def transcribe(self, _audio) -> str:
            return "Привет, расскажи короткий факт."

    step = [0]

    def scripted_post(_url, **kwargs):
        step[0] += 1
        idx = step[0]
        payload = kwargs["json"]
        msgs = payload["messages"]
        has_tool_result = msgs[-1].get("role") == "tool"
        # Simulate tool round responses
        if has_tool_result:
            return _StressHttpResp(
                200,
                lines=[
                    'data: {"choices":[{"delta":{"content":"Готово, босс. "}}]}'.encode("utf-8"),
                    'data: {"choices":[{"delta":{"content":"Всё проверила."},"finish_reason":"stop"}]}'.encode("utf-8"),
                    b"data: [DONE]",
                ],
            )
        # Every 7th request fails with 429 or timeout before succeeding on fallback
        if idx % 7 == 1:
            return _StressHttpResp(429, payload={"error": {"message": "rate limit"}})
        if idx % 7 == 2:
            raise requests.ConnectTimeout("timeout")
        # Every 9th request rejects tools (HTTP 400) -> client must retry without tools
        if idx % 9 == 0 and "tools" in payload:
            return _StressHttpResp(400, payload={"error": {"message": "tools unsupported"}})
        # Every 11th request drops mid-stream before first complete sentence -> fallback!
        if idx % 11 == 0:
            class _BrokenStream(_StressHttpResp):
                def iter_lines(self):
                    yield b'data: {"choices":[{"delta":{"content":"' + "Обрыв на полуслове,".encode("utf-8") + b'"}}]}'
                    raise TypeError("broken chunk")
            return _BrokenStream(200)
        # Every 5th request triggers a multi-tool batch without `index`
        if idx % 5 == 0 and "tools" in payload:
            return _StressHttpResp(
                200,
                lines=[
                    'data: {"choices":[{"delta":{"tool_calls":[{"id":"c1","function":{"name":"get_weather","arguments":"{\\"cities\\":[\\"Москва и Казань\\"]}"}}]}}]}'.encode("utf-8"),
                    'data: {"choices":[{"delta":{"tool_calls":[{"id":"c2","function":{"name":"remember_fact","arguments":"{\\"fact\\":\\"Тестовый факт\\"}"}}]},"finish_reason":"tool_calls"}]}'.encode("utf-8"),
                    b"data: [DONE]",
                ],
            )
        # Normal multi-sentence Russian SSE stream with UTF-8 bytes
        return _StressHttpResp(
            200,
            lines=[
                'data: {"choices":[{"delta":{"content":"Первая фраза для теста. "}}]}'.encode("utf-8"),
                'data: {"choices":[{"delta":{"content":"Вторая фраза с числом 42 и датой 12.12.26."},"finish_reason":"stop"}]}'.encode("utf-8"),
                b"data: [DONE]",
            ],
        )

    chain = [
        Endpoint("cf-mistral", "https://cf/{account_id}", "m1", "CLOUDFLARE_API_TOKEN"),
        Endpoint("cf-llama70b", "https://cf/{account_id}", "m2", "CLOUDFLARE_API_TOKEN"),
        Endpoint("or-gemma", "https://or", "g1", "OPENROUTER_API_KEY"),
    ]
    llm = LLMClient(chain=chain, env=ENV, post=scripted_post)

    class _TrackS:
        def find(self, q):
            return SearchResult(SearchStatus.FOUND, Track("1", "2", q, "Кино"))

    class _ArtistS:
        def find(self, q):
            from friday.artist_search import Artist, ArtistResult
            return ArtistResult(SearchStatus.FOUND, Artist("1", q))

    class _L:
        def launch(self, _l, _t):
            return LaunchResult(LaunchStatus.STARTED)

    music_ctrl = _StressMusic()
    handlers = {
        "memory": make_memory_handler(memory, on_forgotten=history.clear),
        "screen": lambda _t: None,
        "weather": make_weather_handler(weather, saved_cities=lambda: ("Москва", "Казань")),
        "wave_mood": lambda _t: None,
        "wave_card": lambda _t: None,
        "wave": lambda _t: None,
        "play": lambda _t: None,
        "artist": lambda _t: None,
        "windows": lambda _t: None,
        "launcher": lambda _t: None,
        "music": make_music_handler(music_ctrl),
    }
    tools = (
        make_weather_tool(weather, saved_cities=lambda: ("Москва", "Казань")),
        *make_memory_tools(memory, on_forgotten=history.clear),
        *make_music_tools(
            controller=music_ctrl,
            track_search=_TrackS(),
            track_launcher=_L(),
            artist_search=_ArtistS(),
            artist_launcher=_L(),
            wave_launcher=type("W", (), {"launch": lambda self: WaveStatus.STARTED})(),
            mood_launcher=type("M", (), {"launch": lambda self, _m: MoodStatus.STARTED})(),
            card_launcher=type("C", (), {"launch": lambda self, _q: CardResult(CardStatus.STARTED, "Рок")})(),
        ),
    )

    played_audio: list[bytes] = []

    def speak_sync(text: str) -> None:
        safe_normalize_for_speech(text)
        played_audio.append(b"RIFF")

    def speak_streaming(chunks) -> None:
        speak_stream(
            chunks,
            played_audio.append,
            engine=lambda t: (safe_normalize_for_speech(t), b"RIFF0000")[1],
            on_chunk=lambda t, s: bus.publish(SpeechChunkStarted(t, s)),
        )

    states: list[State] = []
    bus.subscribe(lambda e: states.append(e.state) if isinstance(e, StateChanged) else None)

    assistant = Assistant(
        _FakeStt(),
        llm,
        speak=speak_sync,
        speak_stream=speak_streaming,
        system_prompt=lambda: build_system_prompt(
            capabilities=describe_capabilities(handlers.keys()),
            saved_cities=("Москва", "Казань"),
        ),
        events=bus,
        history=history,
        commands=build_command_chain(handlers),
        tools=tools,
    )

    prompts = [
        "пауза",
        "погода",
        "Сравни погоду сегодня в Москве и Питере",
        "запомни, что я люблю джаз",
        "Расскажи что-нибудь интересное",
        "что ты обо мне помнишь?",
        "забудь про джаз",
        "следующий трек",
    ]

    for i in range(100):
        if i % 10 == 0:
            turn = assistant.handle_audio(np.ones(400, dtype=np.float32))
        else:
            turn = assistant.handle_text(prompts[i % len(prompts)])
        assert turn is not None
        assert states[-1] is State.IDLE
        assert len(history) <= 8
        total_chars = sum(len(u) + len(a) for u, a in history._exchanges)
        assert total_chars <= 2500

    assert len(js_scripts) > 100
    assert math.isfinite(island_model.body_w) and math.isfinite(island_model.body_h)


def test_tts_numbers_and_stream_adversarial_stress() -> None:
    samples = [
        "В 1990 году, 24-25 годах, цена 1 500 рублей и 1 000 000 человек.",
        "Сегодня 12.12.26, время 14:00 и 09:05, до 20 июня, с 5 по 7 января.",
        "25 °C, ветер 5 м/с, 120 км/ч, 16 ГБ, 144 Гц, $5, 5 €, №5, ответ 1/2, 2 + 2 = 4.",
        "Python 3.12 на 192.168.0.1, видеокарта RTX 5050, телефон +7 999 123-45-67, XXI век.",
        "Blink-182, 50 Cent, 21 Savage, 7 Seconds, 500 млн ₽, 200 тыс. шт.",
        "Огромное число " + ("9" * 60) + " и дробь 3.1415926!",
        "Пусто... --- === +++ %%% №№№ °°° $$$ €€€",
    ] * 25

    t0 = time.perf_counter()
    acc = SentenceAccumulator()
    emitted: list[str] = []
    for text in samples:
        norm = safe_normalize_for_speech(text)
        assert not any(ch.isdigit() for ch in norm)
        for ch in text:
            emitted.extend(acc.feed(ch))
    tail = acc.flush()
    if tail:
        emitted.append(tail)

    played = speak_stream(
        emitted[:30],
        lambda _b: None,
        engine=lambda chunk: safe_normalize_for_speech(chunk).encode("utf-8"),
        max_parallel=2,
    )
    assert played > 0
    assert (time.perf_counter() - t0) < 3.0


def test_island_model_2000_frame_event_storm() -> None:
    bus = UiEventBus()
    model = IslandModel(measure=lambda text: (min(420.0, len(text) * 6.5), 22.0 * (1 + len(text) // 40)), line_height=22.0)

    class _Adapter:
        def __getattr__(self, name):
            fn = getattr(model, name, None)
            if callable(fn):
                return fn
            return lambda *_a, **_kw: None

        def reveal_chunk(self, s: int, e: int, sec: float) -> None:
            model.reveal_chunk(s, e, sec, now_ref[0])

    now_ref = [0.0]
    IslandBridge(bus, _Adapter(), timer_factory=_NoopTimer).start()

    for frame in range(2000):
        t = frame * 0.016
        now_ref[0] = t
        if frame % 250 == 0:
            bus.publish(StateChanged(State.SPEAKING))
            bus.publish(AssistantReplyChunk("Первая длинная фраза для проверки."))
            bus.publish(SpeechChunkStarted("Первая длинная фраза для проверки.", 0.8))
        elif frame % 250 == 40:
            bus.publish(AssistantReplyChunk("Вторая фраза тоже не короткая."))
            bus.publish(SpeechChunkStarted("Вторая фраза тоже не короткая.", 0.8))
            bus.publish(MessageAdded("assistant", "Первая длинная фраза для проверки. Вторая фраза тоже не короткая."))
        elif frame % 250 == 120:
            bus.publish(StateChanged(State.IDLE))
        elif frame % 180 == 10:
            bus.publish(InputIndicatorTriggered("lang", "RU", True))
        elif frame % 180 == 30:
            bus.publish(VolumeIndicatorTriggered(frame % 100, frame % 360 == 0))
        elif frame % 180 == 60:
            bus.publish(WinNotificationArrived(frame, "Mail", "aumid", "Title", "Body"))
        elif frame % 180 == 90:
            bus.publish(LyricsFrameChanged(frame, "Строка первая", "Строка вторая"))
            bus.publish(TrackChanged("Track", "Artist", playing=True, position=t, duration=180.0, live=True))
        elif frame % 300 == 0:
            bus.publish(SystemAudioSilentChanged(frame % 600 == 0))

        model.tick(0.016, t)
        assert math.isfinite(model.body_w) and model.body_w > 0
        assert math.isfinite(model.body_h) and model.body_h > 0
        assert math.isfinite(model.expand)


def test_weather_client_multithreaded_stress(tmp_path: Path) -> None:
    client = _fake_weather_client(tmp_path)
    cities = [("Москва", "Казань"), ("Питер",), ("Москва", "Несуществующий"), ("Уфа", "Самара")]

    def worker(i: int) -> list[str]:
        outcomes = client.fetch_many(cities[i % len(cities)], saved_cities=("Москва",))
        return [o.target for o in outcomes if o.report is not None or o.error is not None]

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(worker, range(80)))
    assert len(results) == 80
    assert (tmp_path / "geo.json").exists()
