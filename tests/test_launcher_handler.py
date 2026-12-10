"""Tests for make_launcher_handler and command-chain integration."""

from __future__ import annotations

from friday.assistant import CommandReply
from friday.command_chain import COMMAND_ORDER, build_command_chain
from friday.launcher_catalog import LauncherCatalog
from friday.launcher_handler import make_launcher_handler
from friday.music_handler import make_music_handler
from friday.windows_handler import make_windows_handler


class _SpyActions:
    def __init__(self, *, fail: bool = False) -> None:
        self.calls: list[tuple[str, str]] = []
        self.fail = fail

    def open_target(self, key: str) -> str:
        if self.fail:
            raise RuntimeError("boom")
        self.calls.append(("open_target", key))
        return f"Открываю {key}."

    def run_scene(self, key: str) -> str:
        if self.fail:
            raise RuntimeError("boom")
        self.calls.append(("run_scene", key))
        return f"Включаю {key}."

    def list_targets(self):
        return ()

    def list_scenes(self):
        return ()


class _FakeWindows:
    def volume_up(self, step: int = 10) -> str:
        return "Громче"

    def volume_down(self, step: int = 10) -> str:
        return "Тише"

    def volume_set(self, percent: int) -> str:
        return f"{percent}%"

    def volume_mute(self) -> str:
        return "Выключила звук."

    def volume_unmute(self) -> str:
        return "Включила звук."

    def minimize_all(self) -> str:
        return "Свернула окна."

    def lock_pc(self) -> str:
        return "Блокирую."

    def open_settings(self) -> str:
        return "Открываю настройки Windows."


class _FakeMusic:
    def pause(self) -> str:
        return "Поставила на паузу."

    def play(self) -> str:
        return "Продолжаю."

    def skip_next(self) -> str:
        return "Включаю следующий."

    def skip_previous(self) -> str:
        return "Возвращаюсь к предыдущему."

    def now_playing(self) -> str:
        return "Ничего не играет."


def test_handler_dispatches_targets_and_scenes_and_speaks() -> None:
    catalog = LauncherCatalog()
    actions = _SpyActions()
    handler = make_launcher_handler(actions, catalog)

    r_app = handler("запусти юниграм")
    assert r_app == CommandReply("Открываю telegram.", spoken=True)

    r_scene = handler("включи игровой режим")
    assert r_scene == CommandReply("Включаю game_mode.", spoken=True)

    assert actions.calls == [
        ("open_target", "telegram"),
        ("run_scene", "game_mode"),
    ]
    assert handler("расскажи анекдот") is None


def test_handler_returns_spoken_fallback_on_exception() -> None:
    catalog = LauncherCatalog()
    handler = make_launcher_handler(_SpyActions(fail=True), catalog)
    reply = handler("открой браузер")
    assert reply is not None
    assert reply.spoken is True
    assert "Не получилось" in reply.text


def test_chain_routes_settings_browser_and_yandex_music_without_conflicts() -> None:
    catalog = LauncherCatalog()
    launcher_spy = _SpyActions()
    handlers = {name: (lambda _t: None) for name in COMMAND_ORDER}
    handlers["windows"] = make_windows_handler(_FakeWindows())
    handlers["launcher"] = make_launcher_handler(launcher_spy, catalog)
    handlers["music"] = make_music_handler(_FakeMusic())
    chain = build_command_chain(handlers)

    assert chain("открой настройки") == CommandReply("Открываю настройки Windows.", spoken=True)
    assert chain("запусти яндекс браузер") == CommandReply("Открываю yandex_browser.", spoken=True)
    assert chain("открой ютуб на яндекс") == CommandReply("Открываю youtube.", spoken=True)
    assert chain("включи яндекс музыку") == CommandReply("Продолжаю.", spoken=False)
    assert chain("включи яндекс") == CommandReply("Продолжаю.", spoken=False)
    assert launcher_spy.calls == [
        ("open_target", "yandex_browser"),
        ("open_target", "youtube"),
    ]
