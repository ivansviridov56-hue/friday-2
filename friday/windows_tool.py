"""Windows desktop control tool exposing volume, minimize, lock and settings to the LLM."""

from __future__ import annotations

import logging
from typing import Any

from friday.llm_tools import ToolSpec
from friday.windows_actions import WindowsActions

log = logging.getLogger(__name__)


def _parse_int(value: Any) -> int | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, str):
        raw = value.strip().rstrip("%")
        if raw.lstrip("+-").isdigit():
            return int(raw)
    return None


def make_windows_tool(actions: WindowsActions) -> ToolSpec:
    """Create the `windows_control` ToolSpec backed by WindowsActions."""

    def handle(args: dict[str, Any]) -> str:
        action = str(args.get("action") or "").strip().lower()
        percent = _parse_int(args.get("percent"))
        try:
            if action == "volume_up":
                if percent is not None and 1 <= percent <= 100:
                    return str(actions.volume_up(percent))
                return str(actions.volume_up())
            if action == "volume_down":
                if percent is not None and 1 <= percent <= 100:
                    return str(actions.volume_down(percent))
                return str(actions.volume_down())
            if action == "volume_set":
                if percent is None or not 0 <= percent <= 100:
                    return "Укажи громкость от 0 до 100 процентов."
                return str(actions.volume_set(percent))
            if action == "volume_mute":
                return str(actions.volume_mute())
            if action == "volume_unmute":
                return str(actions.volume_unmute())
            if action == "minimize_all":
                return str(actions.minimize_all())
            if action == "lock_pc":
                return str(actions.lock_pc())
            if action == "open_settings":
                return str(actions.open_settings())
        except Exception as exc:
            log.warning("windows_tool %s failed: %s", action, type(exc).__name__)
            return "Не получилось выполнить действие Windows."
        return (
            "Неизвестное действие Windows. Доступно: volume_up, volume_down, "
            "volume_set, volume_mute, volume_unmute, minimize_all, lock_pc, open_settings."
        )

    return ToolSpec(
        name="windows_control",
        description=(
            "Управляет Windows по явной просьбе пользователя сделать действие сейчас: "
            "изменить или выключить громкость (volume_up, volume_down, volume_set, "
            "volume_mute, volume_unmute), свернуть все окна (minimize_all), "
            "заблокировать компьютер (lock_pc) или открыть настройки Windows (open_settings). "
            "Не вызывай на общие вопросы вроде «как» или «почему»."
        ),
        parameters={
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": [
                        "volume_up",
                        "volume_down",
                        "volume_set",
                        "volume_mute",
                        "volume_unmute",
                        "minimize_all",
                        "lock_pc",
                        "open_settings",
                    ],
                    "description": "Какое действие Windows выполнить.",
                },
                "percent": {
                    "type": "integer",
                    "description": (
                        "Уровень громкости 0..100 для volume_set или шаг изменения "
                        "1..100 для volume_up / volume_down."
                    ),
                },
            },
            "required": ["action"],
        },
        handler=handle,
    )
