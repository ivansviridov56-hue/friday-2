"""Cloud LLM client with an ordered fallback chain (no-VPN defaults)."""

from __future__ import annotations

import logging
import os
import re
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass

import requests

from friday.llm_stream import try_stream_endpoint
from friday.llm_tools import (
    ToolCallAccumulator,
    ToolCallBatch,
    ToolSpec,
    extract_text_tool_calls,
    run_tool_rounds,
)

log = logging.getLogger(__name__)

CF_URL = (
    "https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1/chat/completions"
)
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

TIMEOUT_S = 15
COOLDOWN_S = 60.0
MAX_TOKENS = 450

_RATE_LIMIT_HEADERS = (
    "x-ratelimit-remaining-requests",
    "x-ratelimit-remaining-tokens",
    "x-ratelimit-remaining",
    "retry-after",
)
_SENTENCE_END_RE = re.compile(r"(?<!\d)[.!?…](?=[»\")\]]*(?:\s|$))")
_NETWORK_ERRORS = frozenset(
    {
        "ConnectionError",
        "ConnectTimeout",
        "ReadTimeout",
        "Timeout",
        "ChunkedEncodingError",
        "RequestException",
    }
)
_CONFIG_ERRORS = frozenset({"key not set", "account id not set"})


@dataclass(frozen=True)
class Endpoint:
    name: str
    url: str
    model: str
    key_env: str


DEFAULT_CHAIN = [
    Endpoint("cf-mistral", CF_URL, "@cf/mistralai/mistral-small-3.1-24b-instruct", "CLOUDFLARE_API_TOKEN"),
    Endpoint("cf-llama70b", CF_URL, "@cf/meta/llama-3.3-70b-instruct-fp8-fast", "CLOUDFLARE_API_TOKEN"),
    Endpoint("or-gemma", OPENROUTER_URL, "google/gemma-4-26b-a4b-it:free", "OPENROUTER_API_KEY"),
    Endpoint("or-free", OPENROUTER_URL, "openrouter/free", "OPENROUTER_API_KEY"),
]


@dataclass(frozen=True)
class Reply:
    text: str
    provider: str
    latency_ms: int
    finish_reason: str | None = None


def classify_failure(reasons: dict[str, str]) -> str:
    """Classify an AllProvidersFailed reasons map as rate_limit/network/config/error."""
    values = [v for v in reasons.values() if v]
    if values and all(v in _CONFIG_ERRORS for v in values):
        return "config"
    active = [v for v in values if v not in _CONFIG_ERRORS]
    if active and any(
        "429" in v or "402" in v or "quota" in v.lower() or "rate" in v.lower()
        for v in active
    ):
        return "rate_limit"
    if active and all(v in _NETWORK_ERRORS for v in active):
        return "network"
    return "error"


class AllProvidersFailed(Exception):
    def __init__(self, reasons: dict[str, str]):
        self.reasons = reasons
        self.kind = classify_failure(reasons)
        text = "; ".join(f"{name}: {why}" for name, why in reasons.items())
        super().__init__(text or "no providers configured")


def trim_history(messages: list[dict], keep: int = 20) -> list[dict]:
    """Keep all system messages and only the last `keep` other messages."""
    system = [m for m in messages if m["role"] == "system"]
    rest = [m for m in messages if m["role"] != "system"]
    return system + rest[-keep:]


def trim_incomplete_sentence(text: str) -> str:
    """Trim a truncated answer back to the last complete sentence when safe."""
    cleaned = text.strip()
    if not cleaned:
        return ""
    stripped_tail = cleaned.rstrip("»\")] ")
    if stripped_tail.endswith((".", "!", "?", "…")):
        return cleaned
    matches = list(_SENTENCE_END_RE.finditer(cleaned))
    if not matches:
        return cleaned
    last = matches[-1]
    end_pos = last.end()
    while end_pos < len(cleaned) and cleaned[end_pos] in "»\")]":
        end_pos += 1
    candidate = cleaned[:end_pos].strip()
    if len(candidate) >= 20 or len(candidate) * 3 >= len(cleaned):
        return candidate
    return cleaned


def _safe_error_detail(response, api_key: str) -> str:
    """Short sanitized error note from an HTTP response without leaking secrets."""
    try:
        data = response.json()
    except Exception:
        return ""
    error = data.get("error", data) if isinstance(data, dict) else data
    raw = error.get("message", "") if isinstance(error, dict) else str(error)
    text = " ".join(str(raw).split())
    if api_key:
        text = text.replace(api_key, "***")
    return text[:80]


def _quota_summary(response) -> str:
    headers = getattr(response, "headers", None)
    if not isinstance(headers, dict) and not hasattr(headers, "get"):
        return ""
    parts: list[str] = []
    lower_map = {str(k).lower(): str(v) for k, v in headers.items()}
    for name in _RATE_LIMIT_HEADERS:
        val = lower_map.get(name)
        if val is not None and val.strip():
            parts.append(f"{name}={val.strip()[:24]}")
    return " ".join(parts)


class LLMClient:
    def __init__(self, chain=None, env=None, post=requests.post, clock=time.monotonic):
        self._chain = list(DEFAULT_CHAIN if chain is None else chain)
        self._env = os.environ if env is None else env
        self._post = post
        self._clock = clock
        self._blocked_until: dict[str, float] = {}

    def _run_chain(self, runner: Callable[[Endpoint], Reply | str]) -> Reply:
        reasons: dict[str, str] = {}
        ready = []
        for endpoint in self._chain:
            problem = self._config_problem(endpoint)
            if problem:
                reasons[endpoint.name] = problem
            else:
                ready.append(endpoint)
        now = self._clock()
        active = [e for e in ready if self._blocked_until.get(e.name, 0.0) <= now]
        for endpoint in active or ready:
            outcome = runner(endpoint)
            if isinstance(outcome, Reply):
                return outcome
            reasons[endpoint.name] = outcome
            self._blocked_until[endpoint.name] = self._clock() + COOLDOWN_S
            log.warning("provider %s failed: %s", endpoint.name, outcome)
        raise AllProvidersFailed(reasons)

    def ask(
        self,
        messages: list[dict],
        *,
        timeout: float | None = None,
        max_tokens: int | None = None,
        tools: Sequence[ToolSpec] | None = None,
    ) -> Reply:
        timeout = TIMEOUT_S if timeout is None else timeout
        max_tokens = MAX_TOKENS if max_tokens is None else max_tokens
        tool_specs = tuple(tools or ())
        return self._run_chain(
            lambda ep: run_tool_rounds(
                ep.name,
                messages,
                tool_specs,
                lambda msgs, tp: self._try(ep, msgs, timeout, max_tokens, tp),
                clock=self._clock,
                reply_cls=Reply,
            )
        )

    def ask_stream(
        self,
        messages: list[dict],
        *,
        on_sentence: Callable[[str], None] | None = None,
        timeout: float | None = None,
        max_tokens: int | None = None,
        tools: Sequence[ToolSpec] | None = None,
    ) -> Reply:
        timeout = TIMEOUT_S if timeout is None else timeout
        max_tokens = MAX_TOKENS if max_tokens is None else max_tokens
        tool_specs = tuple(tools or ())

        def attempt(endpoint: Endpoint) -> Reply | str:
            url = self._resolve_url(endpoint)
            key = self._env[endpoint.key_env].strip()
            return run_tool_rounds(
                endpoint.name,
                messages,
                tool_specs,
                lambda msgs, tp: try_stream_endpoint(
                    endpoint.name,
                    endpoint.model,
                    url,
                    key,
                    msgs,
                    timeout,
                    max_tokens,
                    post=self._post,
                    clock=self._clock,
                    on_sentence=on_sentence,
                    quota_fn=_quota_summary,
                    error_detail_fn=_safe_error_detail,
                    reply_cls=Reply,
                    tools_payload=tp,
                ),
                clock=self._clock,
                reply_cls=Reply,
            )

        return self._run_chain(attempt)

    def _config_problem(self, endpoint: Endpoint) -> str:
        if not self._env.get(endpoint.key_env, "").strip():
            return "key not set"
        if "{account_id}" in endpoint.url and not self._env.get("CLOUDFLARE_ACCOUNT_ID", "").strip():
            return "account id not set"
        return ""

    def _resolve_url(self, endpoint: Endpoint) -> str:
        return endpoint.url.replace("{account_id}", self._env.get("CLOUDFLARE_ACCOUNT_ID", "").strip())

    def _try(
        self,
        endpoint: Endpoint,
        messages: list[dict],
        timeout: float,
        max_tokens: int,
        tools_payload: list[dict] | None = None,
    ) -> Reply | ToolCallBatch | str:
        url = self._resolve_url(endpoint)
        key = self._env[endpoint.key_env].strip()
        started = self._clock()
        payload: dict = {"model": endpoint.model, "messages": messages, "max_tokens": max_tokens}
        if tools_payload:
            payload["tools"] = tools_payload
            payload["tool_choice"] = "auto"
        try:
            response = self._post(url, headers={"Authorization": f"Bearer {key}"}, json=payload, timeout=timeout)
            quota = _quota_summary(response)
            if quota:
                log.info("provider %s quota: %s", endpoint.name, quota)
            if response.status_code != 200:
                detail = _safe_error_detail(response, key)
                return f"HTTP {response.status_code} ({detail})" if detail else f"HTTP {response.status_code}"
            choice = response.json()["choices"][0]
            message = choice["message"]
            finish_reason = choice.get("finish_reason")
            text = (message.get("content") or "").strip()
            raw_tools = message.get("tool_calls")
        except requests.RequestException as exc:
            return type(exc).__name__
        except (KeyError, IndexError, TypeError, ValueError, AttributeError):
            return "bad response format"
        if isinstance(raw_tools, list) and raw_tools:
            acc = ToolCallAccumulator()
            acc.feed(raw_tools)
            calls = acc.calls()
            if calls:
                return ToolCallBatch(calls, partial_text=text)
        if tools_payload and text:
            tool_names = frozenset(
                str(t.get("function", {}).get("name") or "")
                for t in tools_payload
                if isinstance(t, dict)
            ) - {""}
            text_calls = extract_text_tool_calls(text, tool_names)
            if text_calls:
                return ToolCallBatch(text_calls)
        if not text:
            return "empty answer"
        if finish_reason == "length":
            log.warning("provider %s truncated answer at max_tokens=%d", endpoint.name, max_tokens)
            text = trim_incomplete_sentence(text)
        latency = int((self._clock() - started) * 1000)
        return Reply(text, endpoint.name, latency, finish_reason=finish_reason)
