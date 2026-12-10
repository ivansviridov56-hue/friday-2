"""Tests for LLM tool calling, streaming tool rounds, and get_weather tool."""

from __future__ import annotations

import json
from collections.abc import Iterable

import numpy as np

from friday.assistant import Assistant, CommandReply
from friday.llm import Endpoint, LLMClient, Reply
from friday.llm_tools import (
    ToolCall,
    ToolCallAccumulator,
    ToolSpec,
    execute_tool_calls,
    extract_text_tool_calls,
)
from friday.ui_events import MessageAdded, UiEventBus
from friday.weather_client import (
    CityFetchOutcome,
    CityNotFoundError,
    DayForecast,
    RateLimitError,
    WeatherError,
    WeatherReport,
)
from friday.weather_tool import make_weather_tool

ENV = {"CLOUDFLARE_ACCOUNT_ID": "acc", "CLOUDFLARE_API_TOKEN": "tok", "OPENROUTER_API_KEY": "or"}
MSGS = [{"role": "system", "content": "SYS"}, {"role": "user", "content": "Стоит ли брать зонт?"}]


def _report(city: str, temp_now: int = 5, desc: str = "ясно") -> WeatherReport:
    days = (
        DayForecast("2026-12-09", 0, desc, 2, 6, 10, 3),
        DayForecast("2026-12-10", 61, "небольшой дождь", 1, 4, 80, 5),
        DayForecast("2026-12-11", 2, "облачно", 0, 3, 20, 4),
        DayForecast("2026-12-12", 0, "ясно", -1, 2, 10, 2),
        DayForecast("2026-12-13", 0, "ясно", -2, 1, 10, 3),
    )
    return WeatherReport(city, temp_now, temp_now - 2, 0, desc, 4, days[0], days[1], days)


class _FakeWeatherClient:
    def __init__(self, mapping: dict[str, WeatherReport | Exception]) -> None:
        self._mapping = mapping
        self.calls: list[tuple[tuple[str, ...], tuple[str, ...], dict[str, str]]] = []

    def fetch_many(self, targets, saved_cities=(), aliases=None):
        self.calls.append((tuple(targets), tuple(saved_cities), dict(aliases or {})))
        out: list[CityFetchOutcome] = []
        for t in targets:
            item = self._mapping.get(t, CityNotFoundError(t))
            if isinstance(item, Exception):
                out.append(CityFetchOutcome(t, error=item))
            else:
                out.append(CityFetchOutcome(t, report=item))
        return out


class _FakeHttpResponse:
    def __init__(self, status_code: int, payload: dict | None = None, lines: list[str] | None = None):
        self.status_code = status_code
        self._payload = payload or {}
        self._lines = lines
        self.headers = {"Content-Type": "text/event-stream"} if lines is not None else {"Content-Type": "application/json"}
        self.closed = False

    def json(self) -> dict:
        return self._payload

    def iter_lines(self):
        return iter(self._lines or ())

    def close(self) -> None:
        self.closed = True


class _ScriptedPost:
    def __init__(self, *responses) -> None:
        self.responses = list(responses)
        self.payloads: list[dict] = []

    def __call__(self, url, **kwargs):
        self.payloads.append(kwargs["json"])
        return self.responses.pop(0)


def test_tool_call_accumulator_merges_streamed_fragments() -> None:
    acc = ToolCallAccumulator()
    acc.feed([{"index": 0, "id": "c1", "function": {"name": "get_wea", "arguments": '{"cities":'}}])
    acc.feed([{"index": 0, "function": {"name": "ther", "arguments": '["Казань"]}'}}])
    assert acc.calls() == (ToolCall("c1", "get_weather", '{"cities":["Казань"]}'),)


def test_execute_tool_calls_handles_unknown_invalid_json_and_errors() -> None:
    def boom(_args):
        raise RuntimeError("boom")

    spec = ToolSpec("ok", "desc", {"type": "object"}, lambda a: f"x={a.get('v')}")
    bad_spec = ToolSpec("fail", "desc", {"type": "object"}, boom)
    res = execute_tool_calls(
        [spec, bad_spec],
        [
            ToolCall("1", "ok", '{"v": 42}'),
            ToolCall("2", "missing", "{}"),
            ToolCall("3", "ok", "{bad json"),
            ToolCall("4", "fail", "{}"),
        ],
    )
    assert [r["role"] for r in res] == ["tool", "tool", "tool", "tool"]
    assert res[0]["content"] == "x=42"
    assert "Unknown tool" in res[1]["content"]
    assert "Invalid JSON" in res[2]["content"]
    assert "RuntimeError" in res[3]["content"]


def test_weather_tool_handles_cities_saved_fallback_and_errors() -> None:
    client = _FakeWeatherClient(
        {"Москва": _report("Москва", 5), "Казань": _report("Казань", 2), "Лимит": RateLimitError("429")}
    )
    tool = make_weather_tool(client, saved_cities=lambda: ("Москва",), aliases=lambda: {"Питер": "Санкт-Петербург"})

    res_multi = tool.handler({"cities": ["Москва", "Казань"], "horizon": "tomorrow"})
    assert "Москве" in res_multi and "Казани" in res_multi and "дождь" in res_multi

    res_saved = tool.handler({"day_offset": 2})
    assert "Москв" in res_saved and "Послезавтра" in res_saved

    res_over = tool.handler({"day_offset": 10})
    assert "семь дней" in res_over

    res_limit = tool.handler({"city": "Лимит"})
    assert "ограничил" in res_limit

    empty_tool = make_weather_tool(client, saved_cities=lambda: ())
    assert "нет сохранённых городов" in empty_tool.handler({})


def test_llm_ask_executes_tool_call_and_returns_final_reply() -> None:
    tool = ToolSpec(
        "get_weather",
        "weather",
        {"type": "object"},
        lambda args: f"В городе {args['cities'][0]} завтра +4 и дождь.",
    )
    script = _ScriptedPost(
        _FakeHttpResponse(
            200,
            payload={
                "choices": [
                    {
                        "message": {
                            "content": "",
                            "tool_calls": [
                                {
                                    "id": "call_1",
                                    "type": "function",
                                    "function": {
                                        "name": "get_weather",
                                        "arguments": '{"cities":["Казань"]}',
                                    },
                                }
                            ],
                        },
                        "finish_reason": "tool_calls",
                    }
                ]
            },
        ),
        _FakeHttpResponse(
            200,
            payload={
                "choices": [
                    {
                        "message": {"content": "Да, босс, завтра в Казани дождь — зонт пригодится."},
                        "finish_reason": "stop",
                    }
                ]
            },
        ),
    )
    chain = [Endpoint("cf-mistral", "https://example.invalid/{account_id}", "m", "CLOUDFLARE_API_TOKEN")]
    reply = LLMClient(chain=chain, env=ENV, post=script).ask(MSGS, tools=[tool])
    assert isinstance(reply, Reply)
    assert "зонт пригодится" in reply.text
    assert "tools" in script.payloads[0]
    assert script.payloads[1]["messages"][-1]["role"] == "tool"
    assert "дождь" in script.payloads[1]["messages"][-1]["content"]


def test_llm_ask_retries_without_tools_when_provider_rejects_tools() -> None:
    tool = ToolSpec("get_weather", "weather", {"type": "object"}, lambda _a: "ok")
    script = _ScriptedPost(
        _FakeHttpResponse(400, payload={"error": {"message": "tools are not supported"}}),
        _FakeHttpResponse(
            200,
            payload={"choices": [{"message": {"content": "Отвечаю без инструментов."}, "finish_reason": "stop"}]},
        ),
    )
    chain = [Endpoint("or-free", "https://example.invalid", "openrouter/free", "OPENROUTER_API_KEY")]
    reply = LLMClient(chain=chain, env=ENV, post=script).ask(MSGS, tools=[tool])
    assert reply.text == "Отвечаю без инструментов."
    assert "tools" in script.payloads[0]
    assert "tools" not in script.payloads[1]


def test_llm_ask_stream_handles_streamed_tool_call_and_streams_final_answer() -> None:
    tool = ToolSpec(
        "get_weather",
        "weather",
        {"type": "object"},
        lambda args: f"Погода в {args['cities'][0]}: +3, дождь.",
    )
    tool_sse = [
        'data: {"choices":[{"delta":{"tool_calls":[{"index":0,"id":"c1","function":{"name":"get_weather","arguments":"{\\"cities\\":"}}]}}]}',
        'data: {"choices":[{"delta":{"tool_calls":[{"index":0,"function":{"arguments":"[\\"Казань\\"]}"}}]},"finish_reason":"tool_calls"}]}',
        "data: [DONE]",
    ]
    final_sse = [
        'data: {"choices":[{"delta":{"content":"В Казани завтра дождь. "}}]}',
        'data: {"choices":[{"delta":{"content":"Лучше возьми зонт."},"finish_reason":"stop"}]}',
        "data: [DONE]",
    ]
    script = _ScriptedPost(
        _FakeHttpResponse(200, lines=tool_sse),
        _FakeHttpResponse(200, lines=final_sse),
    )
    chain = [Endpoint("cf-mistral", "https://example.invalid/{account_id}", "m", "CLOUDFLARE_API_TOKEN")]
    emitted: list[str] = []
    reply = LLMClient(chain=chain, env=ENV, post=script).ask_stream(
        MSGS, on_sentence=emitted.append, tools=[tool]
    )
    assert emitted == ["В Казани завтра дождь.", "Лучше возьми зонт."]
    assert reply.text == "В Казани завтра дождь. Лучше возьми зонт."
    assert json.loads(script.payloads[1]["messages"][-2]["tool_calls"][0]["function"]["arguments"]) == {
        "cities": ["Казань"]
    }


def test_assistant_hybrid_keeps_direct_commands_local_and_passes_tools_to_llm() -> None:
    class FakeStt:
        def transcribe(self, _audio) -> str:
            return "стоит ли брать зонт"

    class RecordingBrain:
        def __init__(self) -> None:
            self.seen_tools = None

        def ask(self, messages, **kwargs) -> Reply:
            raise AssertionError("ask should not run")

        def ask_stream(self, messages, *, on_sentence=None, tools=None, **kwargs) -> Reply:
            self.seen_tools = tuple(tools or ())
            if on_sentence is not None:
                on_sentence("Возьми зонт.")
            return Reply("Возьми зонт.", "cf-mistral", 10)

    weather_tool = ToolSpec("get_weather", "weather", {"type": "object"}, lambda _a: "дождь")
    brain = RecordingBrain()
    spoken: list[str] = []
    bus = UiEventBus()
    events: list = []
    bus.subscribe(events.append)

    assistant = Assistant(
        FakeStt(),
        brain,
        speak=spoken.append,
        speak_stream=lambda chunks: spoken.extend(chunks),
        system_prompt="SYS",
        events=bus,
        commands=lambda q: CommandReply("локально") if q == "погода" else None,
        tools=(weather_tool,),
    )

    local_turn = assistant.handle_text("погода")
    assert local_turn is not None and local_turn.local_reply == "локально"
    assert brain.seen_tools is None

    llm_turn = assistant.handle_audio(np.ones(100, dtype=np.float32))
    assert llm_turn is not None and llm_turn.reply is not None
    assert brain.seen_tools == (weather_tool,)
    assert spoken == ["локально", "Возьми зонт."]
    assert any(isinstance(e, MessageAdded) and e.text == "Возьми зонт." for e in events)


def test_tool_call_accumulator_keeps_distinct_calls_without_index() -> None:
    acc = ToolCallAccumulator()
    acc.feed([{"id": "c1", "function": {"name": "get_weather", "arguments": '{"cities":["Москва"]}'}}])
    acc.feed([{"id": "c2", "function": {"name": "get_weather", "arguments": '{"cities":["Питер"]}'}}])
    assert acc.calls() == (
        ToolCall("c1", "get_weather", '{"cities":["Москва"]}'),
        ToolCall("c2", "get_weather", '{"cities":["Питер"]}'),
    )


def test_weather_tool_splits_joined_city_strings() -> None:
    client = _FakeWeatherClient({"Москва": _report("Москва", 5), "Питер": _report("Санкт-Петербург", 2)})
    tool = make_weather_tool(client)
    res = tool.handler({"cities": ["Москва и Питер"], "horizon": "today"})
    assert "Москве" in res and "Санкт-Петербурге" in res
    assert client.calls[-1][0] == ("Москва", "Питер")


def test_extract_text_tool_calls_parses_mistral_json_and_ignores_prose() -> None:
    allowed = {"open_app_or_scene", "windows_control"}
    raw_arr = '[{"name": "open_app_or_scene", "arguments": {"kind": "app_or_site", "name": "yandex_browser"}}]'
    calls = extract_text_tool_calls(raw_arr, allowed)
    assert calls is not None and len(calls) == 1
    assert calls[0].name == "open_app_or_scene"
    assert json.loads(calls[0].arguments_json) == {"kind": "app_or_site", "name": "yandex_browser"}

    fenced = '```json\n{"name": "windows_control", "arguments": {"action": "volume_set", "percent": 50}}\n```'
    single = extract_text_tool_calls(fenced, allowed)
    assert single is not None and single[0].name == "windows_control"

    assert extract_text_tool_calls('[{"name": "unknown", "arguments": {}}]', allowed) is None
    assert extract_text_tool_calls("Открываю Яндекс Браузер.", allowed) is None


def test_ask_stream_executes_text_serialized_tool_calls_without_speaking_json() -> None:
    def sse_text(text: str) -> list[str]:
        return [
            "data: " + json.dumps({"choices": [{"delta": {"content": text[:20]}, "finish_reason": None}]}),
            "data: " + json.dumps({"choices": [{"delta": {"content": text[20:]}, "finish_reason": None}]}),
            "data: " + json.dumps({"choices": [{"delta": {}, "finish_reason": "stop"}]}),
            "data: [DONE]",
        ]

    raw_json = '[{"name": "open_app_or_scene", "arguments": {"kind": "app_or_site", "name": "yandex_browser"}}]'
    post = _ScriptedPost(
        _FakeHttpResponse(200, lines=sse_text(raw_json)),
        _FakeHttpResponse(200, lines=sse_text("Открыла Яндекс Браузер.")),
    )
    executed: list[dict] = []
    tool = ToolSpec(
        "open_app_or_scene",
        "open",
        {"type": "object"},
        lambda a: (executed.append(a), "Запускаю Яндекс Браузер.")[1],
    )
    emitted: list[str] = []
    reply = LLMClient(
        chain=[Endpoint("cf-mistral", "m", "https://cf", "CLOUDFLARE_API_TOKEN")],
        env=ENV,
        post=post,
    ).ask_stream(MSGS, on_sentence=emitted.append, tools=[tool])

    assert executed == [{"kind": "app_or_site", "name": "yandex_browser"}]
    assert emitted == ["Открыла Яндекс Браузер."]
    assert reply.text == "Открыла Яндекс Браузер."


def test_ask_non_stream_executes_text_serialized_tool_calls() -> None:
    post = _ScriptedPost(
        _FakeHttpResponse(
            200,
            payload={
                "choices": [
                    {
                        "message": {
                            "content": '[{"name": "open_app_or_scene", "arguments": {"name": "steam"}}]'
                        },
                        "finish_reason": "stop",
                    }
                ]
            },
        ),
        _FakeHttpResponse(
            200,
            payload={"choices": [{"message": {"content": "Запустила Steam."}, "finish_reason": "stop"}]},
        ),
    )
    executed: list[dict] = []
    tool = ToolSpec(
        "open_app_or_scene",
        "open",
        {"type": "object"},
        lambda a: (executed.append(a), "Запускаю Steam.")[1],
    )
    reply = LLMClient(
        chain=[Endpoint("cf-mistral", "m", "https://cf", "CLOUDFLARE_API_TOKEN")],
        env=ENV,
        post=post,
    ).ask(MSGS, tools=[tool])

    assert executed == [{"name": "steam"}]
    assert reply.text == "Запустила Steam."
