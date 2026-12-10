"""Orchestrate one turn: STT (or given text) -> commands -> LLM -> history -> TTS."""

from __future__ import annotations

import logging
import queue
import threading
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

import numpy as np

from friday.history import ConversationHistory
from friday.llm import AllProvidersFailed, Reply
from friday.ui_events import (
    AssistantReplyChunk,
    MessageAdded,
    State,
    StateChanged,
    UiEventBus,
)

log = logging.getLogger(__name__)

FAILURE_PHRASE = "Не получилось достучаться до нейросети. Попробуй ещё раз."
RATE_LIMIT_PHRASE = (
    "Лимиты бесплатных нейросетей сейчас исчерпаны. Попробуй через минуту или чуть позже."
)
NETWORK_PHRASE = (
    "Не получилось связаться с нейросетью: проверь интернет или попробуй ещё раз."
)
CONFIG_PHRASE = "Не настроены ключи для нейросети. Проверь настройки."
_FAILURE_BY_KIND = {
    "rate_limit": RATE_LIMIT_PHRASE,
    "network": NETWORK_PHRASE,
    "config": CONFIG_PHRASE,
}


class Transcriber(Protocol):
    def transcribe(self, audio: np.ndarray) -> str: ...


class Brain(Protocol):
    def ask(self, messages: list[dict]) -> Reply: ...


@dataclass(frozen=True)
class CommandReply:
    """Answer of a local command. `spoken=False`: no TTS; `island=False`: no island text."""

    text: str
    spoken: bool = True
    island: bool = True


@dataclass(frozen=True)
class Turn:
    heard: str
    reply: Reply | None  # None when every LLM provider failed or a command answered
    local_reply: str | None = None  # answer of a local command (no LLM involved)


class Assistant:
    def __init__(
        self,
        stt: Transcriber,
        llm: Brain,
        speak: Callable[[str], object],
        system_prompt: str | Callable[[], str],
        history: ConversationHistory | None = None,
        failure_phrase: str | None = None,
        events: UiEventBus | None = None,
        commands: Callable[[str], CommandReply | None] | None = None,
        speak_stream: Callable[[Iterable[str]], object] | None = None,
        tools: Sequence[Any] = (),
    ) -> None:
        self._stt = stt
        self._llm = llm
        self._speak = speak
        self._speak_stream = speak_stream
        self._system_prompt = system_prompt
        self._history = history if history is not None else ConversationHistory()
        self._custom_failure_phrase = failure_phrase
        self._events = events or UiEventBus()
        self._commands = commands
        self._tools = tuple(tools)

    def handle_audio(self, audio: np.ndarray) -> Turn | None:
        """Run one turn. Returns None if nothing was heard."""
        self._set_state(State.THINKING)
        try:
            return self._run_turn(audio)
        finally:
            self._set_state(State.IDLE)

    def handle_text(self, text: str) -> Turn | None:
        """Run one turn from an already recognized phrase (the wake word path)."""
        self._set_state(State.THINKING)
        try:
            return self._run_text(text.strip())
        finally:
            self._set_state(State.IDLE)

    def _run_turn(self, audio: np.ndarray) -> Turn | None:
        return self._run_text(self._stt.transcribe(audio).strip())

    def _run_text(self, heard: str) -> Turn | None:
        if not heard:
            log.info("nothing heard")
            return None
        self._events.publish(MessageAdded("user", heard))
        local = self._try_command(heard)
        if local is not None:
            self._events.publish(
                MessageAdded("assistant", local.text, spoken=local.spoken, island=local.island)
            )
            if local.spoken:
                self._say(local.text)
            return Turn(heard, None, local_reply=local.text)

        messages = [{"role": "system", "content": self._current_system_prompt()}]
        messages += self._history.messages_with(heard)

        ask_stream = getattr(self._llm, "ask_stream", None)
        if self._speak_stream is not None and callable(ask_stream):
            return self._run_streamed_llm(heard, messages, ask_stream)

        try:
            reply = self._llm.ask(messages, tools=self._tools) if self._tools else self._llm.ask(messages)
        except AllProvidersFailed as exc:
            log.warning("all providers failed: %s", exc)
            phrase = self._failure_message(exc)
            self._events.publish(MessageAdded("assistant", phrase))
            self._say(phrase)
            return Turn(heard, None)

        # before speaking: keep it even if TTS fails
        self._history.add_exchange(heard, reply.text)
        self._events.publish(MessageAdded("assistant", reply.text))
        self._say(reply.text)
        return Turn(heard, reply)

    def _run_streamed_llm(
        self,
        heard: str,
        messages: list[dict],
        ask_stream: Callable[..., Reply],
    ) -> Turn:
        sentence_queue: queue.SimpleQueue[str | None] = queue.SimpleQueue()
        speaker_thread: threading.Thread | None = None

        def run_speech() -> None:
            assert self._speak_stream is not None
            try:
                self._speak_stream(iter(sentence_queue.get, None))
            except Exception:
                log.exception("speech failed")

        def on_sentence(sentence: str) -> None:
            nonlocal speaker_thread
            if not sentence:
                return
            self._events.publish(AssistantReplyChunk(sentence))
            if speaker_thread is None:
                self._set_state(State.SPEAKING)
                speaker_thread = threading.Thread(
                    target=run_speech, name="assistant-speech", daemon=True
                )
                speaker_thread.start()
            sentence_queue.put(sentence)

        try:
            reply = (
                ask_stream(messages, on_sentence=on_sentence, tools=self._tools)
                if self._tools
                else ask_stream(messages, on_sentence=on_sentence)
            )
            self._history.add_exchange(heard, reply.text)
            self._events.publish(MessageAdded("assistant", reply.text))
            return Turn(heard, reply)
        except AllProvidersFailed as exc:
            log.warning("all providers failed: %s", exc)
            phrase = self._failure_message(exc)
            self._events.publish(MessageAdded("assistant", phrase))
            self._say(phrase)
            return Turn(heard, None)
        finally:
            if speaker_thread is not None:
                sentence_queue.put(None)
                speaker_thread.join()

    def _current_system_prompt(self) -> str:
        """The prompt may be a function, so it can reflect what changed since the last turn."""
        source = self._system_prompt
        return source() if callable(source) else source

    def _try_command(self, heard: str) -> CommandReply | None:
        if self._commands is None:
            return None
        try:
            return self._commands(heard)
        except Exception:  # a broken command must not kill the turn
            log.exception("command handler failed")
            return None

    def _say(self, text: str) -> None:
        self._set_state(State.SPEAKING)
        try:
            self._speak(text)
        except Exception:  # a broken speaker must not kill the loop
            log.exception("speech failed")

    def _failure_message(self, exc: AllProvidersFailed) -> str:
        if self._custom_failure_phrase is not None:
            return self._custom_failure_phrase
        return _FAILURE_BY_KIND.get(exc.kind, FAILURE_PHRASE)

    def _set_state(self, state: State) -> None:
        self._events.publish(StateChanged(state))
