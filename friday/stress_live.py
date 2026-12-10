"""Manual live stress runner against configured cloud LLM + Open-Meteo + local handlers."""

from __future__ import annotations

import argparse
import logging
import tempfile
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from friday.assistant import Assistant, Turn
from friday.command_chain import build_command_chain, describe_capabilities
from friday.history import ConversationHistory
from friday.llm import LLMClient
from friday.memory_handler import make_memory_handler
from friday.memory_store import MemoryStore
from friday.memory_tool import make_memory_tools
from friday.music_handler import make_music_handler
from friday.persona import build_system_prompt
from friday.tts_stream import speak_stream
from friday.ui_events import AssistantReplyChunk, UiEventBus
from friday.weather_client import WeatherClient
from friday.weather_handler import make_weather_handler
from friday.weather_tool import make_weather_tool

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class StressCase:
    name: str
    prompt: str
    expect_local: bool = False


DEFAULT_CASES: tuple[StressCase, ...] = (
    StressCase("local_weather", "погода в Москве", expect_local=True),
    StressCase("local_memory_recall", "что ты обо мне помнишь?", expect_local=True),
    StressCase("llm_time", "Какой сегодня день недели и сколько сейчас времени?"),
    StressCase("llm_stream_3sent", "Расскажи в трёх коротких предложениях про Солнце."),
    StressCase("llm_weather_umbrella", "Стоит ли завтра брать зонт в Казань?"),
    StressCase("llm_weather_compare", "Сравни погоду сегодня в Москве и Питере."),
    StressCase("llm_memory_add", "Запиши себе на будущее, что я сейчас гоняю стресс-тест."),
    StressCase("llm_memory_forget", "Удали из памяти то, что я говорил про стресс-тест."),
)


@dataclass(frozen=True)
class StressOutcome:
    name: str
    ok: bool
    provider: str
    latency_ms: int
    ttfs_ms: int | None
    preview: str


class _NullStt:
    def transcribe(self, _audio) -> str:
        return ""


def _build_assistant(temp_dir: Path, saved_cities: Sequence[str]) -> tuple[Assistant, UiEventBus]:
    bus = UiEventBus()
    memory = MemoryStore(temp_dir / "facts.json")
    history = ConversationHistory()
    weather = WeatherClient(geo_cache_path=temp_dir / "geo_cache.json")

    def noop(*_args, **_kwargs):
        return None

    class _NoopMusic:
        def pause(self) -> str:
            return "Пауза"
        def play(self) -> str:
            return "Продолжаю"
        def skip_next(self) -> str:
            return "Следующий трек"
        def skip_previous(self) -> str:
            return "Предыдущий трек"
        def now_playing(self) -> str:
            return "Музыка не играет."

    handlers = {
        "memory": make_memory_handler(memory, on_forgotten=history.clear),
        "screen": lambda _t: None,
        "weather": make_weather_handler(weather, saved_cities=lambda: tuple(saved_cities)),
        "wave_mood": lambda _t: None,
        "wave_card": lambda _t: None,
        "wave": lambda _t: None,
        "play": lambda _t: None,
        "artist": lambda _t: None,
        "windows": lambda _t: None,
        "launcher": lambda _t: None,
        "music": make_music_handler(_NoopMusic()),
    }
    caps = describe_capabilities(handlers.keys())
    tools = (
        make_weather_tool(weather, saved_cities=lambda: tuple(saved_cities)),
        *make_memory_tools(memory, on_forgotten=history.clear),
    )

    def fake_speak_stream(chunks) -> None:
        speak_stream(chunks, noop, engine=lambda _text: b"RIFF0000WAVE")

    assistant = Assistant(
        _NullStt(),
        LLMClient(),
        speak=noop,
        speak_stream=fake_speak_stream,
        system_prompt=lambda: build_system_prompt(capabilities=caps, saved_cities=saved_cities),
        events=bus,
        history=history,
        commands=build_command_chain(handlers),
        tools=tools,
    )
    return assistant, bus


def run_stress(
    *,
    rounds: int = 1,
    delay_s: float = 0.5,
    cases: Sequence[StressCase] = DEFAULT_CASES,
    assistant_factory: Callable[[Path], tuple[Assistant, UiEventBus]] | None = None,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.perf_counter,
) -> list[StressOutcome]:
    """Run live stress scenarios inside an isolated temp directory (never touches user memory)."""
    outcomes: list[StressOutcome] = []
    with tempfile.TemporaryDirectory(prefix="friday-stress-") as tmp:
        root = Path(tmp)
        assistant, bus = (
            assistant_factory(root)
            if assistant_factory is not None
            else _build_assistant(root, ("Москва", "Казань"))
        )
        for round_idx in range(max(1, rounds)):
            for case in cases:
                first_chunk_ms: list[int | None] = [None]
                started = clock()

                def on_event(ev) -> None:
                    if isinstance(ev, AssistantReplyChunk) and first_chunk_ms[0] is None:
                        first_chunk_ms[0] = int((clock() - started) * 1000)

                bus.subscribe(on_event)
                try:
                    turn: Turn | None = assistant.handle_text(case.prompt)
                finally:
                    bus.unsubscribe(on_event)
                elapsed = int((clock() - started) * 1000)
                if case.expect_local:
                    ok = turn is not None and turn.local_reply is not None
                    provider = "local"
                    preview = (turn.local_reply or "") if turn else ""
                else:
                    ok = turn is not None and turn.reply is not None and bool(turn.reply.text.strip())
                    provider = turn.reply.provider if (turn and turn.reply) else "failed"
                    preview = turn.reply.text if (turn and turn.reply) else ""
                label = case.name if rounds == 1 else f"r{round_idx + 1}:{case.name}"
                outcomes.append(
                    StressOutcome(label, ok, provider, elapsed, first_chunk_ms[0], preview[:72])
                )
                if delay_s > 0:
                    sleep(delay_s)
    return outcomes


def main(argv: Sequence[str] | None = None) -> int:
    from dotenv import load_dotenv

    parser = argparse.ArgumentParser(description="Live stress test for Friday 2.0 brain & tools.")
    parser.add_argument("--rounds", type=int, default=1, help="Number of passes (default: 1)")
    parser.add_argument("--delay", type=float, default=0.5, help="Pause between turns in seconds")
    args = parser.parse_args(argv)
    load_dotenv()
    logging.basicConfig(level=logging.INFO)
    results = run_stress(rounds=args.rounds, delay_s=args.delay)
    passed = sum(1 for r in results if r.ok)
    for r in results:
        ttfs = f"{r.ttfs_ms}ms" if r.ttfs_ms is not None else "-"
        mark = "OK  " if r.ok else "FAIL"
        print(f"[{mark}] {r.name:<26} {r.provider:<12} total={r.latency_ms:>5}ms ttfs={ttfs:<6} {r.preview}")
    print(f"Summary: {passed}/{len(results)} passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
