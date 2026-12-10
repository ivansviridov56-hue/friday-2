"""Streaming SSE support and sentence boundary splitting for Cloud LLM responses."""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import Any

import requests

from friday.llm_tools import (
    ToolCallAccumulator,
    ToolCallBatch,
    extract_text_tool_calls,
    might_start_text_tool_call,
)

log = logging.getLogger(__name__)

_SENTENCE_SPLIT_RE = re.compile(r"([.!?…][»\")\]]*)\s+(?=\S)")
_ABBREV_END_RE = re.compile(
    r"(?:^|[\s(])(?:г|гг|тыс|млн|млрд|трлн|руб|коп|шт|чел|экз|"
    r"сек|мин|см|мм|км|кг|гр|ул|д|кв|стр|рис|табл|им|пр|ст|в|вв|т|п|"
    r"[А-ЯЁ])\.$",
    re.IGNORECASE,
)
_COMPLETE_END_RE = re.compile(r"[.!?…][»\")\]]*$")


@dataclass(frozen=True)
class StreamChunk:
    delta: str
    finish_reason: str | None = None
    tool_calls: tuple[dict[str, Any], ...] = ()


class _SseError(Exception):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class SentenceAccumulator:
    """Collect streamed deltas and emit complete sentences cleanly."""

    def __init__(self) -> None:
        self._buf = ""
        self._parts: list[str] = []

    @property
    def emitted_count(self) -> int:
        return len(self._parts)

    def feed(self, delta: str) -> list[str]:
        if not delta:
            return []
        self._buf += delta
        emitted: list[str] = []
        search_from = 0
        while True:
            match = _SENTENCE_SPLIT_RE.search(self._buf, search_from)
            if match is None:
                break
            punct = match.group(1)
            prefix = self._buf[: match.start() + len(punct)]
            if punct.startswith(".") and _ABBREV_END_RE.search(prefix):
                search_from = match.end()
                continue
            sentence = prefix.strip()
            self._buf = self._buf[match.end() :]
            search_from = 0
            if sentence:
                self._parts.append(sentence)
                emitted.append(sentence)
        return emitted

    def flush(self, *, truncated: bool = False) -> str | None:
        tail = self._buf.strip()
        self._buf = ""
        if not tail:
            return None
        if truncated and self._parts and not _COMPLETE_END_RE.search(tail):
            return None
        self._parts.append(tail)
        return tail

    def full_text(self) -> str:
        parts = list(self._parts)
        tail = self._buf.strip()
        if tail:
            parts.append(tail)
        return " ".join(parts).strip()


def _format_inline_error(error: Any) -> str:
    if isinstance(error, dict):
        code = error.get("code")
        msg = " ".join(str(error.get("message", "")).split())[:80]
        if code is not None and msg:
            return f"HTTP {code} ({msg})"
        if code is not None:
            return f"HTTP {code}"
        if msg:
            return f"SSE error ({msg})"
    text = " ".join(str(error).split())[:80]
    return f"SSE error ({text})" if text else "SSE error"


def _coerce_text(raw: Any) -> str:
    if raw is None:
        return ""
    if isinstance(raw, str):
        return raw
    if isinstance(raw, list):
        parts: list[str] = []
        for item in raw:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and isinstance(item.get("text"), str):
                parts.append(item["text"])
        return "".join(parts)
    return str(raw)


def _extract_choice_chunk(payload: dict) -> StreamChunk | None:
    if "error" in payload and not payload.get("choices"):
        raise _SseError(_format_inline_error(payload["error"]))
    choices = payload.get("choices")
    if not isinstance(choices, list) or not choices:
        return None
    choice = choices[0]
    if not isinstance(choice, dict):
        return None
    finish = choice.get("finish_reason")
    if finish is not None and not isinstance(finish, str):
        finish = str(finish)
    delta = choice.get("delta")
    if isinstance(delta, dict):
        text = _coerce_text(delta.get("content"))
        raw_tools = delta.get("tool_calls")
        tools = tuple(t for t in raw_tools if isinstance(t, dict)) if isinstance(raw_tools, list) else ()
        if text or tools or finish is not None:
            return StreamChunk(text, finish, tools)
        return None
    message = choice.get("message")
    if isinstance(message, dict):
        text = _coerce_text(message.get("content"))
        raw_tools = message.get("tool_calls")
        tools = tuple(t for t in raw_tools if isinstance(t, dict)) if isinstance(raw_tools, list) else ()
        if text or tools or finish is not None:
            return StreamChunk(text, finish, tools)
    return None


def iter_sse_chunks(response) -> Iterator[StreamChunk]:
    """Yield StreamChunk items from an SSE stream or single JSON fallback."""
    headers = getattr(response, "headers", None) or {}
    content_type = ""
    if hasattr(headers, "get"):
        content_type = str(
            headers.get("content-type", "") or headers.get("Content-Type", "")
        )
    if "application/json" in content_type.lower():
        data = response.json()
        chunk = _extract_choice_chunk(data) if isinstance(data, dict) else None
        if chunk is not None:
            yield chunk
        return

    iter_lines = getattr(response, "iter_lines", None)
    if callable(iter_lines):
        saw_sse = False
        raw_lines: list[str] = []
        for raw in iter_lines():
            line = raw.decode("utf-8", errors="replace") if isinstance(raw, bytes) else str(raw)
            stripped = line.strip()
            if not stripped or stripped.startswith(":"):
                continue
            if stripped.startswith("data:"):
                saw_sse = True
                data_str = stripped[5:].strip()
                if data_str == "[DONE]":
                    return
                try:
                    payload = json.loads(data_str)
                except ValueError:
                    continue
                if isinstance(payload, dict):
                    chunk = _extract_choice_chunk(payload)
                    if chunk is not None:
                        yield chunk
            elif not saw_sse:
                raw_lines.append(stripped)
        if not saw_sse and raw_lines:
            try:
                data = json.loads("".join(raw_lines))
            except ValueError:
                return
            chunk = _extract_choice_chunk(data) if isinstance(data, dict) else None
            if chunk is not None:
                yield chunk
        return

    data = response.json()
    chunk = _extract_choice_chunk(data) if isinstance(data, dict) else None
    if chunk is not None:
        yield chunk


def _post_stream(post: Callable, url: str, headers: dict[str, str], payload: dict, timeout: float):
    try:
        return post(url, headers=headers, json=payload, timeout=timeout, stream=True)
    except TypeError:
        return post(url, headers=headers, json=payload, timeout=timeout)


def try_stream_endpoint(
    endpoint_name: str,
    model: str,
    url: str,
    api_key: str,
    messages: list[dict],
    timeout: float,
    max_tokens: int,
    *,
    post: Callable,
    clock: Callable[[], float],
    on_sentence: Callable[[str], None] | None,
    quota_fn: Callable[[object], str],
    error_detail_fn: Callable[[object, str], str],
    reply_cls: type,
    tools_payload: list[dict] | None = None,
):
    """Stream one endpoint, returning Reply, ToolCallBatch, or an error string."""
    started = clock()
    acc = SentenceAccumulator()
    tool_acc = ToolCallAccumulator()
    finish_reason: str | None = None
    saw_text = False
    interrupted = False
    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens,
        "stream": True,
    }
    if tools_payload:
        payload["tools"] = tools_payload
        payload["tool_choice"] = "auto"

    tool_names = frozenset(
        str(t.get("function", {}).get("name") or "")
        for t in (tools_payload or ())
        if isinstance(t, dict)
    ) - {""}
    hold_for_json = bool(tool_names)
    held_sentences: list[str] = []

    def _emit(sentence: str) -> None:
        if on_sentence is not None and sentence:
            on_sentence(sentence)

    response = None
    try:
        response = _post_stream(
            post, url, {"Authorization": f"Bearer {api_key}"}, payload, timeout
        )
        quota = quota_fn(response)
        if quota:
            log.info("provider %s quota: %s", endpoint_name, quota)
        if response.status_code != 200:
            detail = error_detail_fn(response, api_key)
            return f"HTTP {response.status_code} ({detail})" if detail else f"HTTP {response.status_code}"
        for chunk in iter_sse_chunks(response):
            if chunk.finish_reason is not None:
                finish_reason = chunk.finish_reason
            if chunk.tool_calls:
                tool_acc.feed(chunk.tool_calls)
            if chunk.delta:
                saw_text = True
                for sentence in acc.feed(chunk.delta):
                    if hold_for_json:
                        if might_start_text_tool_call(acc.full_text()):
                            held_sentences.append(sentence)
                            continue
                        hold_for_json = False
                        for held in held_sentences:
                            _emit(held)
                        held_sentences.clear()
                    _emit(sentence)
    except _SseError as exc:
        interrupted = True
        if not saw_text and not tool_acc.calls():
            return exc.reason
        log.warning("provider %s stream error: %s", endpoint_name, exc.reason)
    except requests.RequestException as exc:
        interrupted = True
        if not saw_text and not tool_acc.calls():
            return type(exc).__name__
        log.warning("provider %s stream interrupted: %s", endpoint_name, type(exc).__name__)
    except (KeyError, IndexError, TypeError, ValueError, AttributeError) as exc:
        interrupted = True
        if not saw_text and not tool_acc.calls():
            return "bad response format"
        log.warning("provider %s stream parse interrupted: %s", endpoint_name, type(exc).__name__)
    finally:
        close = getattr(response, "close", None)
        if callable(close):
            try:
                close()
            except Exception:
                pass

    calls = tool_acc.calls()
    if calls and (finish_reason == "tool_calls" or not saw_text):
        return ToolCallBatch(calls, partial_text=acc.full_text())

    if tool_names and saw_text:
        text_calls = extract_text_tool_calls(acc.full_text(), tool_names)
        if text_calls:
            return ToolCallBatch(text_calls)

    for held in held_sentences:
        _emit(held)
    held_sentences.clear()

    if interrupted and acc.emitted_count == 0 and not _COMPLETE_END_RE.search(acc.full_text()):
        return "stream interrupted"

    truncated = finish_reason == "length" or interrupted
    if finish_reason == "length":
        log.warning(
            "provider %s truncated streamed answer at max_tokens=%d",
            endpoint_name,
            max_tokens,
        )
    tail = acc.flush(truncated=truncated)
    if tail:
        _emit(tail)
    full = acc.full_text()
    if not full:
        return "empty answer"
    latency = int((clock() - started) * 1000)
    return reply_cls(full, endpoint_name, latency, finish_reason=finish_reason)
