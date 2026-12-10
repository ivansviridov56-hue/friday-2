"""Tests for launcher_tool: LLM tool dispatch for apps, websites, scenes and errors."""

from __future__ import annotations

from friday.launcher_catalog import LauncherCatalog
from friday.launcher_tool import make_launcher_tool


class _SpyActions:
    def __init__(self, *, fail: bool = False) -> None:
        self.calls: list[tuple[str, str]] = []
        self.fail = fail

    def open_target(self, key: str) -> str:
        if self.fail:
            raise RuntimeError("boom")
        self.calls.append(("open_target", key))
        return f"Запускаю {key}."

    def run_scene(self, key: str) -> str:
        if self.fail:
            raise RuntimeError("boom")
        self.calls.append(("run_scene", key))
        return f"Включаю {key}."

    def list_targets(self):
        return ()

    def list_scenes(self):
        return ()


def test_launcher_tool_opens_apps_sites_and_scenes() -> None:
    catalog = LauncherCatalog()
    spy = _SpyActions()
    tool = make_launcher_tool(spy, catalog)

    assert tool.name == "open_app_or_scene"
    assert "Яндекс Браузер" in tool.description
    assert "Игровой режим" in tool.description

    assert tool.handler({"kind": "app_or_site", "name": "телегу"}).startswith("Запускаю telegram.")
    assert tool.handler({"kind": "app_or_site", "name": "youtube"}).startswith("Запускаю youtube.")
    assert tool.handler({"kind": "scene", "name": "Игровой режим"}).startswith("Включаю game_mode.")
    assert spy.calls == [
        ("open_target", "telegram"),
        ("open_target", "youtube"),
        ("run_scene", "game_mode"),
    ]


def test_launcher_tool_tolerates_cross_kind_and_lists_catalog() -> None:
    catalog = LauncherCatalog(
        custom_targets={"ВС Код": {"exe": r"C:\Apps\Code.exe", "aliases": ["редактор"]}},
        custom_scenes={"работа": [{"kind": "music_pause"}]},
        custom_scene_aliases={"работа": ["за работу"]},
    )
    spy = _SpyActions()
    tool = make_launcher_tool(spy, catalog)

    assert tool.handler({"kind": "app_or_site", "name": "рабочий режим"}).startswith("Включаю work_mode.")
    assert tool.handler({"kind": "scene", "name": "стим"}).startswith("Запускаю steam.")

    listed = tool.handler({"kind": "list"})
    assert "Яндекс Браузер" in listed
    assert "Игровой режим" in listed
    assert "ВС Код (редактор)" in listed
    assert "работа (за работу)" in listed
    assert spy.calls == [
        ("run_scene", "work_mode"),
        ("open_target", "steam"),
    ]


def test_launcher_tool_refuses_unknown_targets_and_handles_errors() -> None:
    catalog = LauncherCatalog()
    spy = _SpyActions()
    tool = make_launcher_tool(spy, catalog)

    unknown = tool.handler({"kind": "app_or_site", "name": "дискорд"})
    assert "безопасном списке" in unknown
    assert spy.calls == []

    unknown_scene = tool.handler({"kind": "scene", "name": "ночной"})
    assert "Не знаю такой сцены" in unknown_scene

    empty_name = tool.handler({"kind": "app_or_site", "name": ""})
    assert "Укажи название" in empty_name

    bad_kind = tool.handler({"kind": "shell", "name": "calc"})
    assert "Неизвестный тип" in bad_kind

    failing = make_launcher_tool(_SpyActions(fail=True), catalog)
    assert failing.handler({"kind": "app_or_site", "name": "стим"}) == "Не получилось выполнить запуск."
