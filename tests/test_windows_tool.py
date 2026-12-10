"""Tests for the LLM windows_control tool."""

from __future__ import annotations

from friday.windows_tool import make_windows_tool


class _SpyActions:
    def __init__(self, *, fail: bool = False) -> None:
        self.calls: list[str] = []
        self._fail = fail

    def _maybe_fail(self) -> None:
        if self._fail:
            raise RuntimeError("os failure")

    def volume_up(self, step: int = 10) -> str:
        self._maybe_fail()
        self.calls.append(f"volume_up:{step}")
        return f"Громкость: {50 + step}%."

    def volume_down(self, step: int = 10) -> str:
        self._maybe_fail()
        self.calls.append(f"volume_down:{step}")
        return f"Громкость: {50 - step}%."

    def volume_set(self, percent: int) -> str:
        self._maybe_fail()
        self.calls.append(f"volume_set:{percent}")
        return f"Громкость: {percent}%."

    def volume_mute(self) -> str:
        self._maybe_fail()
        self.calls.append("volume_mute")
        return "Звук выключен."

    def volume_unmute(self) -> str:
        self._maybe_fail()
        self.calls.append("volume_unmute")
        return "Звук включён."

    def minimize_all(self) -> str:
        self._maybe_fail()
        self.calls.append("minimize_all")
        return "Свернула."

    def lock_pc(self) -> str:
        self._maybe_fail()
        self.calls.append("lock_pc")
        return "Блокирую."

    def open_settings(self) -> str:
        self._maybe_fail()
        self.calls.append("open_settings")
        return "Открываю настройки."


def test_windows_tool_dispatches_every_action() -> None:
    spy = _SpyActions()
    tool = make_windows_tool(spy)

    assert "60" in tool.handler({"action": "volume_up"})
    assert "65" in tool.handler({"action": "volume_up", "percent": 15})
    assert "40" in tool.handler({"action": "volume_down"})
    assert "30" in tool.handler({"action": "volume_down", "percent": 20})
    assert "45" in tool.handler({"action": "volume_set", "percent": "45%"})
    assert "выключен" in tool.handler({"action": "volume_mute"})
    assert "включён" in tool.handler({"action": "volume_unmute"})
    assert "Свернула" in tool.handler({"action": "minimize_all"})
    assert "Блокирую" in tool.handler({"action": "lock_pc"})
    assert "настройки" in tool.handler({"action": "open_settings"})

    assert spy.calls == [
        "volume_up:10",
        "volume_up:15",
        "volume_down:10",
        "volume_down:20",
        "volume_set:45",
        "volume_mute",
        "volume_unmute",
        "minimize_all",
        "lock_pc",
        "open_settings",
    ]


def test_windows_tool_validates_volume_set_and_unknown_action() -> None:
    spy = _SpyActions()
    tool = make_windows_tool(spy)

    assert "от 0 до 100" in tool.handler({"action": "volume_set"})
    assert "от 0 до 100" in tool.handler({"action": "volume_set", "percent": 150})
    assert "от 0 до 100" in tool.handler({"action": "volume_set", "percent": True})
    assert "Неизвестное действие" in tool.handler({"action": "reboot"})
    assert spy.calls == []


def test_windows_tool_handles_action_exceptions() -> None:
    tool = make_windows_tool(_SpyActions(fail=True))
    assert "Не получилось" in tool.handler({"action": "lock_pc"})
