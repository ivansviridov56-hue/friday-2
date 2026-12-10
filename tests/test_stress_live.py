"""Unit tests for the live stress CLI runner using fake assistant wiring."""

from __future__ import annotations

from pathlib import Path

from friday.assistant import Assistant, CommandReply
from friday.llm import Reply
from friday.stress_live import StressCase, run_stress
from friday.ui_events import AssistantReplyChunk, UiEventBus


def test_run_stress_collects_local_and_streamed_outcomes() -> None:
    def factory(_tmp: Path) -> tuple[Assistant, UiEventBus]:
        bus = UiEventBus()

        class _Brain:
            def ask(self, _m, **_kw):
                raise AssertionError("stream expected")

            def ask_stream(self, _m, *, on_sentence=None, **_kw):
                if on_sentence is not None:
                    on_sentence("Ответ готов.")
                return Reply("Ответ готов.", "cf-mistral", 12)

        assistant = Assistant(
            type("S", (), {"transcribe": lambda self, _a: ""})(),
            _Brain(),
            speak=lambda _t: None,
            speak_stream=lambda chunks: list(chunks),
            system_prompt="SYS",
            events=bus,
            commands=lambda q: CommandReply("локально") if q == "погода" else None,
        )
        return assistant, bus

    cases = (
        StressCase("loc", "погода", expect_local=True),
        StressCase("llm", "расскажи про солнце", expect_local=False),
    )
    outcomes = run_stress(rounds=2, delay_s=0.0, cases=cases, assistant_factory=factory)
    assert len(outcomes) == 4
    assert all(o.ok for o in outcomes)
    assert [o.provider for o in outcomes] == ["local", "cf-mistral", "local", "cf-mistral"]
    assert outcomes[1].ttfs_ms is not None


def test_default_assistant_builder_matches_command_order(tmp_path: Path) -> None:
    from friday.stress_live import _build_assistant

    assistant, _bus = _build_assistant(tmp_path, ("Москва",))
    reply = assistant.handle_text("пауза")
    assert reply is not None
    assert reply.local_reply == "Пауза"
