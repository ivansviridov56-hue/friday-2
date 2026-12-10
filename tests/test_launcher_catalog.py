"""Tests for launcher_defaults and launcher_catalog."""

from __future__ import annotations

from friday.launcher_catalog import (
    LauncherCatalog,
    is_safe_exe_path,
    is_safe_http_url,
    parse_launcher_scene_aliases,
    parse_launcher_scenes,
    parse_launcher_targets,
)


def test_default_targets_match_agreed_scope() -> None:
    catalog = LauncherCatalog()
    keys = {t.key for t in catalog.targets()}
    assert {
        "yandex_browser",
        "telegram",
        "steam",
        "youtube",
        "github",
        "explorer",
        "calculator",
        "notepad",
    } <= keys
    assert "discord" not in keys
    assert catalog.resolve_target("дискорд") is None


def test_aliases_resolve_browser_unigram_steam_youtube_and_scenes() -> None:
    catalog = LauncherCatalog()
    assert catalog.resolve_target("Яндекс Браузер").key == "yandex_browser"
    assert catalog.resolve_target("браузер").key == "yandex_browser"
    assert catalog.resolve_target("Юниграм").key == "telegram"
    assert catalog.resolve_target("Телега").key == "telegram"
    assert catalog.resolve_target("Стим").key == "steam"
    assert catalog.resolve_target("ЮтьЮб").key == "youtube"
    assert catalog.resolve_target("youtube").prefer_browser == "yandex_browser"

    assert catalog.resolve_scene("Игровой режим").key == "game_mode"
    assert catalog.resolve_scene("рабочий режим").key == "work_mode"
    assert catalog.resolve_scene("вечерний режим").key == "chill_mode"


def test_url_and_exe_safety_checks() -> None:
    assert is_safe_http_url("https://www.youtube.com/watch?v=1")
    assert is_safe_http_url("http://localhost:3000")
    assert not is_safe_http_url("javascript:alert(1)")
    assert not is_safe_http_url("file:///C:/Windows/System32/cmd.exe")
    assert not is_safe_http_url("ftp://example.com")

    assert is_safe_exe_path(r"%LOCALAPPDATA%\Yandex\YandexBrowser\Application\browser.exe")
    assert not is_safe_exe_path("calc.exe|whoami")
    assert not is_safe_exe_path('calc.exe "bad"')
    assert not is_safe_exe_path("bad\ncmd")


def test_parse_custom_targets_and_scenes_validates_strictly() -> None:
    raw_targets = {
        "почта": {"label": "Почта", "url": "https://mail.yandex.ru"},
        "блендер": {"exe": r"C:\Apps\Blender\blender.exe"},
        "заметки": {"aumid": "Microsoft.WindowsNotepad_8wekyb3d8bbwe!App"},
    }
    parsed_targets = parse_launcher_targets(raw_targets)
    assert parsed_targets is not None
    assert parsed_targets["почта"]["url"] == "https://mail.yandex.ru"

    assert parse_launcher_targets({"bad": {"url": "javascript:1"}}) is None
    assert parse_launcher_targets({"bad": {"exe": "bad|exe"}}) is None
    assert parse_launcher_targets({"bad": {"aumid": "bad aumid!"}}) is None
    assert parse_launcher_targets({"bad": {"label": "empty"}}) is None

    raw_scenes = {
        "стрим": [
            {"kind": "music_pause"},
            {"kind": "volume_set", "percent": 40},
            {"kind": "open", "target": "почта"},
        ]
    }
    parsed_scenes = parse_launcher_scenes(raw_scenes)
    assert parsed_scenes is not None
    assert len(parsed_scenes["стрим"]) == 3

    assert parse_launcher_scenes({"bad": [{"kind": "volume_set", "percent": 150}]}) is None
    assert parse_launcher_scenes({"bad": [{"kind": "volume_set", "percent": True}]}) is None
    assert parse_launcher_scenes({"bad": [{"kind": "shell", "cmd": "dir"}]}) is None

    catalog = LauncherCatalog(custom_targets=parsed_targets, custom_scenes=parsed_scenes)
    assert catalog.resolve_target("почта").url == "https://mail.yandex.ru"
    assert catalog.resolve_scene("стрим").label == "стрим"


def test_custom_aliases_and_live_reload() -> None:
    parsed_targets = parse_launcher_targets(
        {
            "Почта": {
                "url": "https://mail.yandex.ru",
                "aliases": "яндекс почта, письма, Яндекс Почта",
            }
        }
    )
    assert parsed_targets is not None
    assert parsed_targets["Почта"]["aliases"] == ["яндекс почта", "письма"]

    parsed_aliases = parse_launcher_scene_aliases({"Стрим": ["стримить", "эфир"]})
    assert parsed_aliases == {"Стрим": ["стримить", "эфир"]}

    catalog = LauncherCatalog()
    assert catalog.resolve_target("письма") is None
    assert catalog.resolve_scene("эфир") is None

    catalog.reload(
        parsed_targets,
        {"Стрим": [{"kind": "music_pause"}], "работа": [{"kind": "music_pause"}]},
        {**parsed_aliases, "работа": ["за работу"]},
    )
    assert catalog.resolve_target("письма").url == "https://mail.yandex.ru"
    assert catalog.resolve_scene("эфир").label == "Стрим"
    assert catalog.resolve_scene("работу").key == "custom_scene:работа"
    assert catalog.resolve_scene("сцена работа").key == "custom_scene:работа"
    prompt_hint = catalog.format_custom_prompt()
    assert "Почта" in prompt_hint and "письма" in prompt_hint
    assert "работа" in prompt_hint and "за работу" in prompt_hint

    many_aliases = [f"фраза{i}" for i in range(1, 9)]
    catalog.reload(
        {"Яндекс почта": {"url": "https://mail.yandex.ru", "aliases": many_aliases}},
        {"домашняя студия": [{"kind": "music_pause"}]},
        {"домашняя студия": many_aliases},
    )
    assert catalog.resolve_target("яндекс почту").key == "custom:яндекс почта"
    assert catalog.resolve_scene("домашняя студию").key == "custom_scene:домашняя студия"
    capped_hint = catalog.format_custom_prompt()
    assert "фраза5" in capped_hint and "фраза6" not in capped_hint

    catalog.reload({}, {}, {})
    assert catalog.resolve_target("письма") is None
    assert catalog.resolve_scene("эфир") is None
    assert catalog.format_custom_prompt() == ""

