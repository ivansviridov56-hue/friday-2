from __future__ import annotations

from collections.abc import Iterable

import numpy as np

from friday.assistant import RATE_LIMIT_PHRASE, Assistant
from friday.llm import AllProvidersFailed, Reply
from friday.ui_events import AssistantReplyChunk, MessageAdded, State, StateChanged, UiEventBus

AUDIO = np.ones(1600, dtype=np.float32)


class FakeStt:
    def transcribe(self, _audio) -> str:
        return "расскажи про космос"


class StreamingBrain:
    def __init__(self, sentences: list[str] | Exception) -> None:
        self._sentences = sentences

    def ask(self, messages: list[dict]) -> Reply:
        raise AssertionError("ask() should not be called when streaming is enabled")

    def ask_stream(self, messages: list[dict], *, on_sentence=None, **kwargs) -> Reply:
        if isinstance(self._sentences, Exception):
            raise self._sentences
        for sentence in self._sentences:
            if on_sentence is not None:
                on_sentence(sentence)
        return Reply(" ".join(self._sentences), "cf-mistral", 25, finish_reason="stop")


def test_streamed_turn_emits_chunks_speaks_sentences_and_records_history() -> None:
    bus = UiEventBus()
    seen: list = []
    bus.subscribe(seen.append)
    spoken_sentences: list[str] = []

    def speak_stream(chunks: Iterable[str]) -> None:
        spoken_sentences.extend(chunks)

    assistant = Assistant(
        FakeStt(),
        StreamingBrain(["Космос огромен.", "Там тихо."]),
        speak=lambda text: spoken_sentences.append(f"sync:{text}"),
        speak_stream=speak_stream,
        system_prompt="SYS",
        events=bus,
    )
    turn = assistant.handle_audio(AUDIO)
    assert turn is not None and turn.reply is not None
    assert turn.reply.text == "Космос огромен. Там тихо."
    assert spoken_sentences == ["Космос огромен.", "Там тихо."]
    chunks = [e.text for e in seen if isinstance(e, AssistantReplyChunk)]
    assert chunks == ["Космос огромен.", "Там тихо."]
    msgs = [e.text for e in seen if isinstance(e, MessageAdded) and e.role == "assistant"]
    assert msgs == ["Космос огромен. Там тихо."]
    states = [e.state for e in seen if isinstance(e, StateChanged)]
    assert states == [State.THINKING, State.SPEAKING, State.IDLE]
    assert len(assistant._history) == 1


def test_streamed_failure_falls_back_to_sync_failure_phrase() -> None:
    bus = UiEventBus()
    seen: list = []
    bus.subscribe(seen.append)
    sync_spoken: list[str] = []
    stream_called = []
    assistant = Assistant(
        FakeStt(),
        StreamingBrain(AllProvidersFailed({"cf": "HTTP 429"})),
        speak=sync_spoken.append,
        speak_stream=lambda chunks: stream_called.extend(chunks),
        system_prompt="SYS",
        events=bus,
    )
    turn = assistant.handle_audio(AUDIO)
    assert turn is not None and turn.reply is None
    assert stream_called == []
    assert sync_spoken == [RATE_LIMIT_PHRASE]
