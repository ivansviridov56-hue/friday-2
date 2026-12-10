"""LLM tool exposing safe app, website and scene launching."""

from __future__ import annotations

import logging
from typing import Any

from friday.launcher_actions import LauncherActions
from friday.launcher_catalog import LauncherCatalog
from friday.launcher_defaults import normalize_phrase
from friday.llm_tools import ToolSpec

log = logging.getLogger(__name__)


def _format_available(catalog: LauncherCatalog) -> str:
    target_parts: list[str] = []
    for t in catalog.targets():
        if t.key.startswith("custom:"):
            skip = {normalize_phrase(t.label), normalize_phrase(t.key.removeprefix("custom:"))}
            extra = [a for a in t.aliases if a not in skip][:5]
            target_parts.append(f"{t.label} ({', '.join(extra)})" if extra else t.label)
        else:
            target_parts.append(t.label)
    scene_parts: list[str] = []
    for s in catalog.scenes():
        if s.key.startswith("custom_scene:"):
            extra = [a for a in s.aliases if a != normalize_phrase(s.label)][:5]
            scene_parts.append(f"{s.label} ({', '.join(extra)})" if extra else s.label)
        else:
            scene_parts.append(s.label)
    return f"Программы и сайты: {', '.join(target_parts)}. Сцены: {', '.join(scene_parts)}."


def _confirm_if_started(reply: str) -> str:
    if reply.startswith(("Запускаю", "Открываю", "Включаю")):
        return f"{reply} Кратко подтверди пользователю вслух, что выполнила просьбу."
    return reply


def make_launcher_tool(actions: LauncherActions, catalog: LauncherCatalog) -> ToolSpec:
    """Create `open_app_or_scene` ToolSpec backed by LauncherActions and LauncherCatalog."""

    def handle(args: dict[str, Any]) -> str:
        kind = str(args.get("kind") or "app_or_site").strip().lower()
        name = " ".join(str(args.get("name") or "").split())

        if kind == "list":
            return _format_available(catalog)

        if not name:
            return "Укажи название программы, сайта или сцены. " + _format_available(catalog)

        try:
            if kind == "scene":
                scene = catalog.get_scene(name) or catalog.resolve_scene(name)
                if scene is not None:
                    return _confirm_if_started(str(actions.run_scene(scene.key)))
                target = catalog.get_target(name) or catalog.resolve_target(name)
                if target is not None:
                    return _confirm_if_started(str(actions.open_target(target.key)))
                scenes = ", ".join(s.label for s in catalog.scenes())
                return f"Не знаю такой сцены. Доступные сцены: {scenes}."

            if kind in ("app_or_site", "app", "site", "target"):
                target = catalog.get_target(name) or catalog.resolve_target(name)
                if target is not None:
                    return _confirm_if_started(str(actions.open_target(target.key)))
                scene = catalog.get_scene(name) or catalog.resolve_scene(name)
                if scene is not None:
                    return _confirm_if_started(str(actions.run_scene(scene.key)))
                targets = ", ".join(t.label for t in catalog.targets())
                return f"Этого нет в безопасном списке запуска. Доступно: {targets}."
        except Exception as exc:
            log.warning("launcher_tool %s(%s) failed: %s", kind, name, type(exc).__name__)
            return "Не получилось выполнить запуск."

        return "Неизвестный тип запуска. Доступно: app_or_site, scene, list."

    targets_hint = ", ".join(f"{t.label} ({t.key})" for t in catalog.targets())
    scenes_hint = ", ".join(f"{s.label} ({s.key})" for s in catalog.scenes())

    return ToolSpec(
        name="open_app_or_scene",
        description=(
            "Запускает разрешённые программы, открывает сайты или включает пользовательские сцены "
            "по явной просьбе пользователя сделать это сейчас (включая свободные формулировки вроде "
            "«хочу поиграть», «открой телегу», «вруби рабочий режим», «открой Яндекс» = Яндекс Браузер). "
            "Если распознавание речи исказило глагол (например «откойка» = «открой»), всё равно запускай по смыслу. "
            f"Базовые цели: {targets_hint}. Базовые сцены: {scenes_hint}. "
            "Пользовательские программы, сайты и сцены (указанные в системном промпте или через kind='list') "
            "имеют приоритет над базовыми — вызывай их точным названием или алиасом. "
            "Неизвестные программы не выдумывай — если цели нет в списке, честно скажи, что её нет в каталоге."
        ),
        parameters={
            "type": "object",
            "properties": {
                "kind": {
                    "type": "string",
                    "enum": ["app_or_site", "scene", "list"],
                    "description": (
                        "app_or_site — открыть программу или сайт; "
                        "scene — запустить сцену; list — перечислить доступные."
                    ),
                },
                "name": {
                    "type": "string",
                    "description": "Название, алиас или ключ программы, сайта или сцены.",
                },
            },
            "required": ["kind"],
        },
        handler=handle,
    )
