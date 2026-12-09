from __future__ import annotations

import json
import logging

import requests

from friday.llm import AllProvidersFailed, LLMClient
from friday.llm_stream import SentenceAccumulator

ENV = {
    "CLOUDFLARE_ACCOUNT_ID": "ACC",
    "CLOUDFLARE_API_TOKEN": "cf-secret",
    "OPENROUTER_API_KEY": "or-secret",
}
MSGS = [{"role": "user", "content": "привет"}]


class FakeStreamResponse:
    def __init__(self, status_code=200, lines=None, payload=None, headers=None):
        self.status_code = status_code
        self._lines = lines
        self._payload = payload
        self.headers = headers or {}
        self.closed = False

    def iter_lines(self, decode_unicode=True):
        if self._lines is None:
            return iter(())
        return iter(self._lines)

    def json(self):
        if self._payload is None:
            raise ValueError("no json")
        return self._payload

    def close(self):
        self.closed = True


def sse_lines(*parts: str, finish_reason: str | None = "stop") -> list[str]:
    lines: list[str] = [": keepalive", ""]
    for part in parts:
        lines.append(
            "data: "
            + json.dumps({"choices": [{"delta": {"content": part}, "finish_reason": None}]})
        )
    if finish_reason is not None:
        lines.append(
            "data: "
            + json.dumps({"choices": [{"delta": {}, "finish_reason": finish_reason}]})
        )
    lines.append("data: [DONE]")
    return lines


class StreamScript:
    def __init__(self, *outcomes):
        self.outcomes = list(outcomes)
        self.models: list[str] = []
        self.calls: list[dict] = []

    def __call__(self, url, **kwargs):
        self.models.append(kwargs["json"]["model"])
        self.calls.append(kwargs)
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def test_sentence_accumulator_splits_sentences_and_keeps_numbers() -> None:
    acc = SentenceAccumulator()
    assert acc.feed("Температура 3.") == []
    assert acc.feed("14 °C, дата 12.12.2026. ") == []
    assert acc.feed("Завтра") == ["Температура 3.14 °C, дата 12.12.2026."]
    assert acc.feed(" ясно! Правда?") == ["Завтра ясно!"]
    assert acc.flush() == "Правда?"
    assert acc.full_text() == "Температура 3.14 °C, дата 12.12.2026. Завтра ясно! Правда?"


def test_sentence_accumulator_keeps_russian_abbreviations() -> None:
    acc = SentenceAccumulator()
    assert acc.feed("В 1990 г. цена была 5 тыс. рублей. Потом") == [
        "В 1990 г. цена была 5 тыс. рублей."
    ]
    assert acc.flush() == "Потом"


def test_sentence_accumulator_drops_incomplete_tail_when_truncated() -> None:
    acc = SentenceAccumulator()
    assert acc.feed("Первое предложение. Начало втор") == ["Первое предложение."]
    assert acc.flush(truncated=True) is None
    assert acc.full_text() == "Первое предложение."


def test_sentence_accumulator_keeps_single_fragment_if_nothing_else_emitted() -> None:
    acc = SentenceAccumulator()
    assert acc.feed("Оборванный единичный ответ") == []
    assert acc.flush(truncated=True) == "Оборванный единичный ответ"


def test_ask_stream_emits_sentences_incrementally_and_returns_reply() -> None:
    resp = FakeStreamResponse(
        200,
        lines=sse_lines("Привет, ", "босс! ", "Как дела ", "сегодня?"),
    )
    script = StreamScript(resp)
    emitted: list[str] = []
    reply = LLMClient(env=ENV, post=script).ask_stream(MSGS, on_sentence=emitted.append)
    assert emitted == ["Привет, босс!", "Как дела сегодня?"]
    assert reply.text == "Привет, босс! Как дела сегодня?"
    assert reply.provider == "cf-mistral"
    assert reply.finish_reason == "stop"
    assert resp.closed is True
    assert script.calls[0]["json"]["stream"] is True


def test_ask_stream_falls_back_before_first_token() -> None:
    script = StreamScript(
        FakeStreamResponse(429),
        requests.ConnectTimeout(),
        FakeStreamResponse(200, lines=sse_lines("Всё ок.")),
    )
    emitted: list[str] = []
    reply = LLMClient(env=ENV, post=script).ask_stream(MSGS, on_sentence=emitted.append)
    assert reply.provider == "or-gemma"
    assert emitted == ["Всё ок."]


def test_ask_stream_truncation_drops_unfinished_second_sentence(caplog) -> None:
    resp = FakeStreamResponse(
        200,
        lines=sse_lines("Первая фраза. ", "А дальше не догов", finish_reason="length"),
    )
    emitted: list[str] = []
    with caplog.at_level(logging.WARNING, logger="friday.llm_stream"):
        reply = LLMClient(env=ENV, post=StreamScript(resp)).ask_stream(
            MSGS, on_sentence=emitted.append
        )
    assert emitted == ["Первая фраза."]
    assert reply.text == "Первая фраза."
    assert reply.finish_reason == "length"
    assert "truncated" in caplog.text


def test_ask_stream_supports_plain_json_fallback_response() -> None:
    resp = FakeStreamResponse(
        200,
        payload={"choices": [{"message": {"content": "Один. Два."}, "finish_reason": "stop"}]},
        headers={"Content-Type": "application/json"},
    )
    emitted: list[str] = []
    reply = LLMClient(env=ENV, post=StreamScript(resp)).ask_stream(
        MSGS, on_sentence=emitted.append
    )
    assert emitted == ["Один.", "Два."]
    assert reply.text == "Один. Два."


def test_ask_stream_raises_when_all_providers_fail() -> None:
    script = StreamScript(
        FakeStreamResponse(429),
        FakeStreamResponse(429),
        FakeStreamResponse(500),
        FakeStreamResponse(500),
    )
    try:
        LLMClient(env=ENV, post=script).ask_stream(MSGS)
    except AllProvidersFailed as exc:
        assert exc.kind == "rate_limit"
    else:
        raise AssertionError("expected AllProvidersFailed")


def test_ask_stream_decodes_utf8_bytes_without_mojibake() -> None:
    class BytesStreamResponse(FakeStreamResponse):
        def iter_lines(self, decode_unicode=False):
            assert decode_unicode is False
            return iter(line.encode("utf-8") for line in (self._lines or ()))

    raw_line = 'data: {"choices": [{"delta": {"content": "Привет, босс!"}, "finish_reason": "stop"}]}'
    resp = BytesStreamResponse(200, lines=[raw_line, "data: [DONE]"])
    emitted: list[str] = []
    reply = LLMClient(env=ENV, post=StreamScript(resp)).ask_stream(
        MSGS, on_sentence=emitted.append
    )
    assert emitted == ["Привет, босс!"]
    assert reply.text == "Привет, босс!"



def test_ask_stream_classifies_inline_sse_error_as_rate_limit() -> None:
    err_line = 'data: {"error": {"message": "Provider returned error", "code": 429}}'
    script = StreamScript(
        FakeStreamResponse(200, lines=[err_line, "data: [DONE]"]),
        FakeStreamResponse(200, lines=[err_line, "data: [DONE]"]),
        FakeStreamResponse(200, lines=[err_line, "data: [DONE]"]),
        FakeStreamResponse(200, lines=[err_line, "data: [DONE]"]),
    )
    try:
        LLMClient(env=ENV, post=script).ask_stream(MSGS)
    except AllProvidersFailed as exc:
        assert exc.kind == "rate_limit"
        assert "429" in exc.reasons["cf-mistral"]
    else:
        raise AssertionError("expected AllProvidersFailed")


def test_ask_stream_falls_back_when_interrupted_before_first_complete_sentence(caplog) -> None:
    class InterruptedStreamResponse(FakeStreamResponse):
        def iter_lines(self):
            yield 'data: {"choices": [{"delta": {"content": "Сегодня среда,"}}]}'
            raise TypeError("unexpected chunk payload")

    script = StreamScript(
        InterruptedStreamResponse(200),
        FakeStreamResponse(200, lines=sse_lines("Сегодня среда, ", "9 декабря.")),
    )
    emitted: list[str] = []
    with caplog.at_level(logging.WARNING, logger="friday.llm_stream"):
        reply = LLMClient(env=ENV, post=script).ask_stream(MSGS, on_sentence=emitted.append)
    assert reply.provider == "cf-llama70b"
    assert reply.text == "Сегодня среда, 9 декабря."
    assert emitted == ["Сегодня среда, 9 декабря."]
    assert "TypeError" in caplog.text


def test_ask_stream_coerces_structured_content_blocks() -> None:
    raw_line = 'data: {"choices": [{"delta": {"content": [{"type": "text", "text": "Привет!"}]}, "finish_reason": "stop"}]}'
    resp = FakeStreamResponse(200, lines=[raw_line, "data: [DONE]"])
    emitted: list[str] = []
    reply = LLMClient(env=ENV, post=StreamScript(resp)).ask_stream(MSGS, on_sentence=emitted.append)
    assert emitted == ["Привет!"]
    assert reply.text == "Привет!"
