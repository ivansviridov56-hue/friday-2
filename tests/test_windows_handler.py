"""Tests for make_windows_handler command dispatch and error handling.

No real operating-system calls are made. WindowsActions is replaced by a stub.
"""

from __future__ import annotations

import pytest

from friday.assistant import CommandReply
from friday.windows_handler import make_windows_handler


class _StubActions:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def volume_up(self, step: int | None = None) -> str:
        self.calls.append("volume_up" if step is None else f"volume_up:{step}")
        return "Громкость: 60%."

    def volume_down(self, step: int | None = None) -> str:
        self.calls.append("volume_down" if step is None else f"volume_down:{step}")
        return "Громкость: 40%."

    def volume_set(self, percent: int) -> str:
        self.calls.append(f"volume_set:{percent}")
        return f"Громкость: {percent}%."

    def volume_mute(self) -> str:
        self.calls.append("volume_mute")
        return "Звук выключен."

    def volume_unmute(self) -> str:
        self.calls.append("volume_unmute")
        return "Звук включён."

    def minimize_all(self) -> str:
        self.calls.append("minimize_all")
        return "Свернула."

    def lock_pc(self) -> str:
        self.calls.append("lock_pc")
        return "Блокирую."

    def open_settings(self) -> str:
        self.calls.append("open_settings")
        return "Открываю настройки."


class _BrokenActions(_StubActions):
    """Windows actions that always fail."""

    def volume_up(self, step: int | None = None) -> str:
        raise RuntimeError("boom")

    def volume_down(self, step: int | None = None) -> str:
        raise RuntimeError("boom")

    def volume_set(self, percent: int) -> str:
        raise RuntimeError(f"boom at {percent}")

    def volume_mute(self) -> str:
        raise RuntimeError("boom")

    def volume_unmute(self) -> str:
        raise RuntimeError("boom")

    def minimize_all(self) -> str:
        raise RuntimeError("boom")

    def lock_pc(self) -> str:
        raise RuntimeError("boom")

    def open_settings(self) -> str:
        raise RuntimeError("boom")


# ---------------------------------------------------------------------------
# Dispatch
# ---------------------------------------------------------------------------


def test_volume_up_phrase_dispatches_volume_up() -> None:
    stub = _StubActions()
    handler = make_windows_handler(stub)

    reply = handler("прибавь громкость")

    assert reply is not None
    assert "volume_up" in stub.calls
    assert "60" in reply.text


def test_volume_down_phrase_dispatches_volume_down() -> None:
    stub = _StubActions()
    handler = make_windows_handler(stub)

    reply = handler("убавь громкость")

    assert reply is not None
    assert "volume_down" in stub.calls


def test_volume_set_phrase_dispatches_volume_set_with_percent() -> None:
    stub = _StubActions()
    handler = make_windows_handler(stub)

    reply = handler("громкость 30")

    assert reply is not None
    assert "volume_set:30" in stub.calls
    assert "30" in reply.text


def test_volume_mute_phrase_dispatches_mute() -> None:
    stub = _StubActions()
    handler = make_windows_handler(stub)

    reply = handler("выключи звук")

    assert reply is not None
    assert "volume_mute" in stub.calls


def test_volume_unmute_phrase_dispatches_unmute() -> None:
    stub = _StubActions()
    handler = make_windows_handler(stub)

    reply = handler("включи звук")

    assert reply is not None
    assert "volume_unmute" in stub.calls


def test_minimize_all_phrase_dispatches_minimize_all() -> None:
    stub = _StubActions()
    handler = make_windows_handler(stub)

    reply = handler("сверни все окна")

    assert reply is not None
    assert "minimize_all" in stub.calls


def test_lock_phrase_dispatches_lock_pc() -> None:
    stub = _StubActions()
    handler = make_windows_handler(stub)

    reply = handler("заблокируй компьютер")

    assert reply is not None
    assert "lock_pc" in stub.calls


def test_open_settings_phrase_dispatches_open_settings() -> None:
    stub = _StubActions()
    handler = make_windows_handler(stub)

    reply = handler("открой настройки")

    assert reply is not None
    assert "open_settings" in stub.calls


# ---------------------------------------------------------------------------
# Non-commands pass through
# ---------------------------------------------------------------------------


def test_ordinary_phrase_returns_none() -> None:
    stub = _StubActions()
    handler = make_windows_handler(stub)

    reply = handler("расскажи мне что-нибудь")

    assert reply is None
    assert not stub.calls


def test_empty_phrase_returns_none() -> None:
    stub = _StubActions()
    handler = make_windows_handler(stub)

    reply = handler("")

    assert reply is None
    assert not stub.calls


# ---------------------------------------------------------------------------
# Reply properties
# ---------------------------------------------------------------------------


def test_desktop_reply_is_spoken_and_shown_on_island() -> None:
    stub = _StubActions()
    handler = make_windows_handler(stub)

    reply = handler("сверни все окна")

    assert isinstance(reply, CommandReply)
    assert reply.spoken is True
    assert reply.island is True


def test_successful_volume_reply_is_silent_and_skips_island_text() -> None:
    stub = _StubActions()
    handler = make_windows_handler(stub)

    for phrase in ("прибавь громкость", "убавь громкость", "громкость 30", "выключи звук", "включи звук"):
        reply = handler(phrase)
        assert isinstance(reply, CommandReply)
        assert reply.spoken is False
        assert reply.island is False


def test_failed_volume_reply_is_spoken_and_shown() -> None:
    class _FailingVolume(_StubActions):
        def volume_up(self, step: int | None = None) -> str:
            return "Не удалось прочитать громкость."

    handler = make_windows_handler(_FailingVolume())
    reply = handler("прибавь громкость")
    assert reply is not None
    assert reply.spoken is True
    assert reply.island is True


# ---------------------------------------------------------------------------
# Safety net
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "phrase",
    [
        "прибавь громкость",
        "убавь громкость",
        "громкость 30",
        "выключи звук",
        "включи звук",
        "сверни все окна",
        "заблокируй компьютер",
        "открой настройки",
    ],
)
def test_broken_action_returns_fallback_reply(phrase: str) -> None:
    handler = make_windows_handler(_BrokenActions())

    reply = handler(phrase)

    assert reply is not None
    assert reply.text
    assert reply.spoken is True

def test_relative_volume_up_passes_step() -> None:
    stub = _StubActions()
    handler = make_windows_handler(stub)

    reply = handler("прибавь громкость на 15")

    assert reply is not None
    assert "volume_up:15" in stub.calls


def test_relative_volume_down_passes_step() -> None:
    stub = _StubActions()
    handler = make_windows_handler(stub)

    reply = handler("убавь громкость на 20")

    assert reply is not None
    assert "volume_down:20" in stub.calls
