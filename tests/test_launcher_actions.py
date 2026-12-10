"""Tests for launcher_actions: dynamic discovery, browser launch, Store AUMID and scenes."""

from __future__ import annotations

from friday.launcher_actions import (
    Win32LauncherActions,
    expand_env_vars,
    find_executable,
    find_store_aumid,
)
from friday.launcher_catalog import LauncherCatalog


class _FakeWindows:
    def __init__(self) -> None:
        self.volumes: list[int] = []

    def volume_set(self, percent: int) -> str:
        self.volumes.append(percent)
        return f"Громкость: {percent}%."


class _FakeMusic:
    def __init__(self) -> None:
        self.paused = 0

    def pause(self) -> str:
        self.paused += 1
        return "Пауза"


def test_expand_env_vars_and_find_executable_sources() -> None:
    catalog = LauncherCatalog()
    yandex = catalog.get_target("yandex_browser")
    assert yandex is not None
    expected = r"C:\Users\Test\AppData\Local\Yandex\YandexBrowser\Application\browser.exe"
    assert expand_env_vars(yandex.exe_candidates[0], {"LOCALAPPDATA": r"C:\Users\Test\AppData\Local"}) == expected

    found_env = find_executable(
        yandex,
        env={"LOCALAPPDATA": r"C:\Users\Test\AppData\Local"},
        which=lambda _n: None,
        reg_reader=lambda _k, _v: None,
        exists=lambda p: p == expected,
    )
    assert found_env == expected

    steam = catalog.get_target("steam")
    assert steam is not None
    steam_exe = r"D:\Games\Steam\steam.exe"
    found_reg = find_executable(
        steam,
        env={},
        which=lambda _n: None,
        reg_reader=lambda k, v: steam_exe if (k, v) == (r"Software\Valve\Steam", "SteamExe") else None,
        exists=lambda p: p == steam_exe,
    )
    assert found_reg == steam_exe

    calc = catalog.get_target("calculator")
    assert calc is not None
    found_which = find_executable(
        calc,
        env={},
        which=lambda n: r"C:\Windows\System32\calc.exe" if n == "calc.exe" else None,
        reg_reader=lambda _k, _v: None,
        exists=lambda _p: False,
    )
    assert found_which == r"C:\Windows\System32\calc.exe"


def test_find_store_aumid_matches_unigram_package() -> None:
    packages = [
        "Microsoft.WindowsCalculator_11.24_x64__8wekyb3d8bbwe",
        "38833FF26BA1D.UnigramPreview_10.12.0.0_x64__g9c9v27vpyspw",
    ]
    aumid = find_store_aumid(
        ("38833FF26BA1D.UnigramPreview", "38833FFD.Unigram"),
        package_reader=lambda: packages,
    )
    assert aumid == "38833FF26BA1D.UnigramPreview_g9c9v27vpyspw!App"

    fallback = find_store_aumid(
        ("38833FFD.Unigram",),
        package_reader=lambda: ["OtherVendor.UnigramFork_1.0_x64__abc123"],
    )
    assert fallback == "OtherVendor.UnigramFork_abc123!App"

    explicit = find_store_aumid(("Vendor.App_abc!Custom",), package_reader=lambda: [])
    assert explicit == "Vendor.App_abc!Custom"


def test_youtube_prefers_yandex_browser_and_falls_back_when_missing() -> None:
    catalog = LauncherCatalog()
    launched: list[list[str]] = []
    urls: list[str] = []

    actions_yandex = Win32LauncherActions(
        catalog,
        popen=lambda cmd: launched.append(list(cmd)),
        open_url=lambda u: urls.append(u) or True,
        find_exe=lambda t: r"C:\Yandex\browser.exe" if t.key == "yandex_browser" else None,
    )
    reply = actions_yandex.open_target("youtube")
    assert "Яндекс Браузере" in reply
    assert launched == [[r"C:\Yandex\browser.exe", "https://www.youtube.com"]]
    assert urls == []

    actions_fallback = Win32LauncherActions(
        catalog,
        popen=lambda cmd: launched.append(list(cmd)),
        open_url=lambda u: urls.append(u) or True,
        find_exe=lambda _t: None,
    )
    reply_fb = actions_fallback.open_target("youtube")
    assert reply_fb == "Открываю YouTube."
    assert urls == ["https://www.youtube.com"]


def test_telegram_uses_unigram_aumid_and_steam_falls_back_to_uri() -> None:
    catalog = LauncherCatalog()
    opened_aumids: list[str] = []
    opened_uris: list[str] = []

    actions_store = Win32LauncherActions(
        catalog,
        find_exe=lambda _t: None,
        find_aumid=lambda _p: "38833FF26BA1D.UnigramPreview_g9c9v27vpyspw!App",
        open_aumid=lambda a: opened_aumids.append(a) or True,
        open_uri=lambda u: opened_uris.append(u) or True,
    )
    assert actions_store.open_target("telegram") == "Запускаю Telegram."
    assert opened_aumids == ["38833FF26BA1D.UnigramPreview_g9c9v27vpyspw!App"]
    assert opened_uris == []

    actions_uri = Win32LauncherActions(
        catalog,
        find_exe=lambda _t: None,
        find_aumid=lambda _p: None,
        open_aumid=lambda _a: False,
        open_uri=lambda u: opened_uris.append(u) or True,
    )
    assert actions_uri.open_target("steam") == "Запускаю Steam."
    assert opened_uris == ["steam://open/main"]

    actions_missing = Win32LauncherActions(
        catalog,
        find_exe=lambda _t: None,
        find_aumid=lambda _p: None,
        open_aumid=lambda _a: False,
        open_uri=lambda _u: False,
    )
    assert actions_missing.open_target("telegram") == "Не нашла Telegram на компьютере."


def test_run_scene_executes_music_volume_and_app_steps() -> None:
    catalog = LauncherCatalog()
    windows = _FakeWindows()
    music = _FakeMusic()
    launched: list[list[str]] = []
    actions = Win32LauncherActions(
        catalog,
        windows=windows,
        music=music,
        popen=lambda cmd: launched.append(list(cmd)),
        find_exe=lambda t: r"C:\Steam\steam.exe" if t.key == "steam" else None,
    )
    reply = actions.run_scene("game_mode")
    assert "Игровой режим" in reply
    assert "ставлю музыку на паузу" in reply
    assert music.paused == 1
    assert windows.volumes == [50]
    assert launched == [[r"C:\Steam\steam.exe"]]


def test_run_scene_skips_pause_phrase_when_music_not_running() -> None:
    catalog = LauncherCatalog()
    windows = _FakeWindows()

    class _NoMusic:
        def pause(self) -> str:
            return "Не вижу Яндекс Музыку. Запусти её и включи любой трек."

    actions = Win32LauncherActions(
        catalog,
        windows=windows,
        music=_NoMusic(),
        popen=lambda _cmd: None,
        find_exe=lambda t: r"C:\Steam\steam.exe" if t.key == "steam" else None,
    )
    reply = actions.run_scene("game_mode")
    assert "паузу" not in reply
    assert "громкость 50%" in reply
    assert "открываю Steam" in reply

    pause_only_catalog = LauncherCatalog(
        custom_scenes={"Тишина": [{"kind": "music_pause"}], "Звук": [{"kind": "volume_set", "percent": 30}]}
    )
    pause_actions = Win32LauncherActions(pause_only_catalog, music=_NoMusic(), popen=lambda _c: None)
    assert pause_actions.run_scene("custom_scene:тишина") == "Включаю Тишина: музыка не запущена."
    assert pause_actions.run_scene("custom_scene:звук") == "Не удалось выполнить шаги сцены Звук."


def test_non_win32_platform_is_guarded_when_using_real_hooks() -> None:
    actions = Win32LauncherActions(LauncherCatalog(), platform="linux")
    assert "только на Windows" in actions.open_target("steam")
    assert "только на Windows" in actions.run_scene("game_mode")
