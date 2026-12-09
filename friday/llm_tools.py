"""Generic OpenAI-compatible tool definitions, accumulation and round execution."""

from __future__ import annotations

import json
import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

log = logging.getLogger(__name__)

MAX_TOOL_ROUNDS = 2


@dataclass(frozen=True)
class ToolSpec:
    """One local tool exposed to the LLM."""

    name: str
    description: str
    parameters: dict[str, Any]
    handler: Callable[[dict[str, Any]], str]


@dataclass(frozen=True)
class ToolCall:
    """One normalized tool call returned by an OpenAI-compatible LLM."""

    id: str
    name: str
    arguments_json: str


@dataclass(frozen=True)
class ToolCallBatch:
    """Normalized tool calls returned instead of a final text reply."""

    calls: tuple[ToolCall, ...]
    partial_text: str = ""


class ToolCallAccumulator:
    """Collect streamed delta.tool_calls fragments or full message.tool_calls."""

    def __init__(self) -> None:
        self._by_index: dict[int, dict[str, str]] = {}

    def feed(self, raw_calls: Sequence[dict[str, Any]]) -> None:
        for pos, item in enumerate(raw_calls):
            if not isinstance(item, dict):
                continue
            raw_idx = item.get("index")
            idx = raw_idx if isinstance(raw_idx, int) and raw_idx >= 0 else pos
            call_id = item.get("id")
            clean_id = call_id.strip() if isinstance(call_id, str) and call_id.strip() else ""
            existing = self._by_index.get(idx)
            if existing is not None and clean_id and existing["name"] and clean_id != existing["id"]:
                idx = max(self._by_index, default=-1) + 1
            entry = self._by_index.setdefault(
                idx, {"id": clean_id or f"call_{idx}", "name": "", "arguments": ""}
            )
            if clean_id:
                entry["id"] = clean_id
            fn = item.get("function")
            if isinstance(fn, dict):
                name = fn.get("name")
                if isinstance(name, str) and name:
                    entry["name"] += name
                args = fn.get("arguments")
                if isinstance(args, str) and args:
                    entry["arguments"] += args

    def calls(self) -> tuple[ToolCall, ...]:
        result: list[ToolCall] = []
        for idx in sorted(self._by_index):
            entry = self._by_index[idx]
            name = entry["name"].strip()
            if not name:
                continue
            result.append(
                ToolCall(
                    id=entry["id"] or f"call_{idx}",
                    name=name,
                    arguments_json=entry["arguments"] or "{}",
                )
            )
        return tuple(result)


def to_openai_tools(specs: Sequence[ToolSpec]) -> list[dict[str, Any]]:
    return [
        {
            "type": "function",
            "function": {
                "name": spec.name,
                "description": spec.description,
                "parameters": spec.parameters,
            },
        }
        for spec in specs
    ]


def assistant_tool_call_message(
    calls: Sequence[ToolCall],
    content: str = "",
) -> dict[str, Any]:
    return {
        "role": "assistant",
        "content": content,
        "tool_calls": [
            {
                "id": call.id,
                "type": "function",
                "function": {"name": call.name, "arguments": call.arguments_json},
            }
            for call in calls
        ],
    }


def _invoke_one(spec: ToolSpec, arguments_json: str) -> str:
    raw = (arguments_json or "").strip() or "{}"
    try:
        parsed = json.loads(raw)
    except ValueError:
        return "Invalid JSON arguments for tool."
    if not isinstance(parsed, dict):
        return "Tool arguments must be a JSON object."
    try:
        return str(spec.handler(parsed))
    except Exception as exc:
        log.warning("tool %s failed: %s", spec.name, type(exc).__name__)
        return f"Tool {spec.name} failed ({type(exc).__name__})."


def execute_tool_calls(
    specs: Sequence[ToolSpec],
    calls: Sequence[ToolCall],
) -> list[dict[str, Any]]:
    by_name = {spec.name: spec for spec in specs}
    messages: list[dict[str, Any]] = []
    for call in calls:
        spec = by_name.get(call.name)
        output = f"Unknown tool: {call.name}" if spec is None else _invoke_one(spec, call.arguments_json)
        messages.append({"role": "tool", "tool_call_id": call.id, "name": call.name, "content": output})
    return messages


def _tools_rejected(reason: str) -> bool:
    return reason.startswith(("HTTP 400", "HTTP 422"))


def run_tool_rounds(
    endpoint_name: str,
    messages: list[dict],
    tool_specs: Sequence[ToolSpec],
    step: Callable[[list[dict], list[dict] | None], Any],
    *,
    clock: Callable[[], float],
    reply_cls: type,
):
    """Run up to MAX_TOOL_ROUNDS on one endpoint, retrying plain chat if tools are rejected."""
    started = clock()
    working = list(messages)
    tools_payload = to_openai_tools(tool_specs) if tool_specs else None
    for round_idx in range(MAX_TOOL_ROUNDS + 1):
        active_tools = tools_payload if (tools_payload and round_idx < MAX_TOOL_ROUNDS) else None
        outcome = step(working, active_tools)
        if isinstance(outcome, str) and active_tools and round_idx == 0 and _tools_rejected(outcome):
            log.warning(
                "provider %s rejected tools (%s), retrying without tools",
                endpoint_name,
                outcome,
            )
            tools_payload = None
            outcome = step(working, None)
        if isinstance(outcome, reply_cls):
            if round_idx == 0:
                return outcome
            total_ms = int((clock() - started) * 1000)
            return reply_cls(
                outcome.text,
                outcome.provider,
                total_ms,
                finish_reason=outcome.finish_reason,
            )
        if isinstance(outcome, ToolCallBatch):
            log.info(
                "provider %s called tools: %s",
                endpoint_name,
                ", ".join(c.name for c in outcome.calls),
            )
            working.append(assistant_tool_call_message(outcome.calls, outcome.partial_text))
            working.extend(execute_tool_calls(tool_specs, outcome.calls))
            continue
        return outcome
    return "tool loop limit exceeded"
