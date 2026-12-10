"""Tests for launcher_commands: Russian whitelist parsing and non-hijack guarantees."""

from __future__ import annotations

from friday.launcher_catalog import LauncherCatalog
from friday.launcher_commands import (
    LauncherCommandKind,
    parse_launcher_command,
)


def test_parses_default_apps_and_sites() -> None:
    catalog = LauncherCatalog()
    cases = [
        ("открой браузер", "yandex_browser"),
        ("Открой Яндекс Браузер", "yandex_browser"),
        ("запусти яндекс-браузер", "yandex_browser"),
        ("открой яндекс", "yandex_browser"),
        ("запусти яндекс", "yandex_browser"),
        ("Пятница, открой телеграм пожалуйста", "telegram"),
        ("Запусти телеграмму.", "telegram"),
        ("запустите телеграм.", "telegram"),
        ("открой-ка мне Яндекс.", "yandex_browser"),
        ("откой браузер", "yandex_browser"),
        ("откойка мне Яндекс.", "yandex_browser"),
        ("запусти юниграм", "telegram"),
        ("открой unigram", "telegram"),
        ("открой телегу", "telegram"),
        ("открой приложение телеграм", "telegram"),
        ("запусти стим", "steam"),
        ("открой steam", "steam"),
        ("открой ютуб", "youtube"),
        ("открой ютуб на яндекс", "youtube"),
        ("открой ютуб в яндексе", "youtube"),
        ("открой ютуб в яндекс браузере", "youtube"),
        ("открой сайт ютуб", "youtube"),
        ("открой гитхаб", "github"),
        ("открой проводник", "explorer"),
        ("открой калькулятор", "calculator"),
        ("запусти блокнот", "notepad"),
    ]
    for phrase, expected_key in cases:
        req = parse_launcher_command(phrase, catalog)
        assert req is not None, f"failed to parse: {phrase!r}"
        assert req.kind is LauncherCommandKind.OPEN_TARGET
        assert req.key == expected_key


def test_parses_starter_scenes_and_whisper_slips() -> None:
    catalog = LauncherCatalog()
    scene_cases = [
        ("включи игровой режим", "game_mode"),
        ("запусти игровой режим", "game_mode"),
        ("активируй режим игры", "game_mode"),
        ("включи рабочий режим", "work_mode"),
        ("запусти рабочий режим", "work_mode"),
        ("включи режим отдыха", "chill_mode"),
        ("включи вечерний режим", "chill_mode"),
        ("включу игровой режим", "game_mode"),
    ]
    for phrase, expected_key in scene_cases:
        req = parse_launcher_command(phrase, catalog)
        assert req is not None, f"failed to parse scene: {phrase!r}"
        assert req.kind is LauncherCommandKind.RUN_SCENE
        assert req.key == expected_key

    assert parse_launcher_command("открою браузер", catalog).key == "yandex_browser"
    assert parse_launcher_command("запущу стим", catalog).key == "steam"
    assert parse_launcher_command("вруби стим", catalog).key == "steam"
    assert parse_launcher_command("вруби рабочий режим", catalog).key == "work_mode"
    assert parse_launcher_command("открой прогу стим", catalog).key == "steam"


def test_parses_custom_targets_and_accusative_endings() -> None:
    catalog = LauncherCatalog(
        custom_targets={
            "почта": {"url": "https://mail.yandex.ru"},
            "яндекс почта": {"url": "https://mail.yandex.ru"},
        },
        custom_scenes={
            "стрим": [{"kind": "music_pause"}],
            "работа": [{"kind": "volume_set", "percent": 100}],
        },
        custom_scene_aliases={"работа": ["за работу"]},
    )
    req_mail = parse_launcher_command("открой почту", catalog)
    assert req_mail is not None
    assert req_mail.kind is LauncherCommandKind.OPEN_TARGET
    assert req_mail.key == "custom:почта"
    assert parse_launcher_command("открой яндекс почту", catalog).key == "custom:яндекс почта"

    req_scene = parse_launcher_command("включи стрим", catalog)
    assert req_scene is not None
    assert req_scene.kind is LauncherCommandKind.RUN_SCENE
    assert req_scene.key == "custom_scene:стрим"

    for phrase in ("за работу", "сцена работа", "режим работа", "включи работу", "врубай работу"):
        req = parse_launcher_command(phrase, catalog)
        assert req is not None, f"failed to parse custom scene: {phrase!r}"
        assert req.kind is LauncherCommandKind.RUN_SCENE
        assert req.key == "custom_scene:работа"

    assert parse_launcher_command("режим работы", catalog).key == "work_mode"
    assert parse_launcher_command("работа не волк", catalog) is None


def test_rejects_questions_past_tense_negations_and_free_speech() -> None:
    catalog = LauncherCatalog()
    rejected = [
        "",
        "браузер",
        "открыть ютуб?",
        "как открыть браузер",
        "почему не открывается стим",
        "зачем нужен проводник",
        "я уже открыл ютуб",
        "вчера запустила стим",
        "не открывай телеграм",
        "если откроешь браузер",
        "можно открыть калькулятор",
        "я люблю смотреть ютуб",
        "стим сегодня не работает",
        "открой браузер и найди рецепт борща",
        "открой дискорд",
        "открой дверь",
        "включи свет",
        "включи режим сна",
    ]
    for phrase in rejected:
        assert parse_launcher_command(phrase, catalog) is None, f"should ignore: {phrase!r}"


def test_never_hijacks_music_or_windows_settings() -> None:
    catalog = LauncherCatalog()
    non_launcher = [
        "включи музыку",
        "вруби музыку",
        "включи яндекс музыку",
        "открой яндекс музыку",
        "запусти яндекс музыку",
        "включи яндекс",
        "вруби яндекс",
        "включи мою волну",
        "вруби мою волну",
        "включи трек youtube",
        "включи песню стим",
        "открой настройки",
        "открой параметры",
        "открой настройки windows",
    ]
    for phrase in non_launcher:
        assert parse_launcher_command(phrase, catalog) is None, f"hijacked: {phrase!r}"
