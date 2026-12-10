"""Built-in apps, websites and starter scenes for Friday's voice launcher.

Contains safe, non-personal defaults (Yandex Browser, Unigram/Telegram, Steam,
YouTube, GitHub, standard Windows utilities and starter scenes). User-specific
paths are never hardcoded here; everything is discovered dynamically at runtime.
"""

from __future__ import annotations

from dataclasses import dataclass


def normalize_phrase(text: str) -> str:
    return " ".join(text.lower().replace("ё", "е").split())


@dataclass(frozen=True)
class LaunchTarget:
    key: str
    kind: str  # "app" | "site"
    label: str
    aliases: tuple[str, ...]
    exe_candidates: tuple[str, ...] = ()
    app_path_names: tuple[str, ...] = ()
    registry_exe_keys: tuple[tuple[str, str], ...] = ()  # (subkey, value_name)
    aumid_prefixes: tuple[str, ...] = ()
    uri: str | None = None
    url: str | None = None
    prefer_browser: str | None = None


@dataclass(frozen=True)
class SceneStep:
    kind: str  # "open" | "volume_set" | "music_pause"
    target: str = ""
    percent: int = 50


@dataclass(frozen=True)
class SceneSpec:
    key: str
    label: str
    aliases: tuple[str, ...]
    steps: tuple[SceneStep, ...]


DEFAULT_TARGETS: tuple[LaunchTarget, ...] = (
    LaunchTarget(
        key="yandex_browser",
        kind="app",
        label="Яндекс Браузер",
        aliases=(
            "яндекс браузер",
            "браузер",
            "яндекс",
            "yandex browser",
            "yandex",
            "browser",
        ),
        exe_candidates=(
            r"%LOCALAPPDATA%\Yandex\YandexBrowser\Application\browser.exe",
            r"%ProgramFiles%\Yandex\YandexBrowser\Application\browser.exe",
            r"%ProgramFiles(x86)%\Yandex\YandexBrowser\Application\browser.exe",
        ),
        app_path_names=("browser.exe",),
    ),
    LaunchTarget(
        key="telegram",
        kind="app",
        label="Telegram",
        aliases=(
            "телеграм",
            "телеграмм",
            "телеграмма",
            "телега",
            "unigram",
            "юниграм",
            "униграм",
            "telegram",
            "tg",
        ),
        aumid_prefixes=(
            "38833FF26BA1D.UnigramPreview",
            "38833FFD.Unigram",
            "TelegramMessengerLLP.TelegramDesktop",
        ),
        exe_candidates=(
            r"%APPDATA%\Telegram Desktop\Telegram.exe",
            r"%LOCALAPPDATA%\Telegram Desktop\Telegram.exe",
        ),
    ),
    LaunchTarget(
        key="steam",
        kind="app",
        label="Steam",
        aliases=("стим", "steam", "стэм"),
        exe_candidates=(
            r"%ProgramFiles(x86)%\Steam\steam.exe",
            r"%ProgramFiles%\Steam\steam.exe",
        ),
        registry_exe_keys=((r"Software\Valve\Steam", "SteamExe"),),
        uri="steam://open/main",
    ),
    LaunchTarget(
        key="youtube",
        kind="site",
        label="YouTube",
        aliases=("ютуб", "youtube", "ютьюб", "ютубчик"),
        url="https://www.youtube.com",
        prefer_browser="yandex_browser",
    ),
    LaunchTarget(
        key="github",
        kind="site",
        label="GitHub",
        aliases=("гитхаб", "github"),
        url="https://github.com",
        prefer_browser="yandex_browser",
    ),
    LaunchTarget(
        key="explorer",
        kind="app",
        label="Проводник",
        aliases=("проводник", "файлы", "мой компьютер", "explorer"),
        exe_candidates=("explorer.exe",),
    ),
    LaunchTarget(
        key="calculator",
        kind="app",
        label="Калькулятор",
        aliases=("калькулятор", "калькуляторы", "calculator", "calc"),
        exe_candidates=("calc.exe",),
    ),
    LaunchTarget(
        key="notepad",
        kind="app",
        label="Блокнот",
        aliases=("блокнот", "notepad"),
        exe_candidates=("notepad.exe",),
    ),
)

DEFAULT_SCENES: tuple[SceneSpec, ...] = (
    SceneSpec(
        key="game_mode",
        label="Игровой режим",
        aliases=("игровой режим", "режим игры", "режим гейминга"),
        steps=(
            SceneStep("music_pause"),
            SceneStep("volume_set", percent=50),
            SceneStep("open", target="steam"),
        ),
    ),
    SceneSpec(
        key="work_mode",
        label="Рабочий режим",
        aliases=("рабочий режим", "режим работы"),
        steps=(
            SceneStep("open", target="yandex_browser"),
            SceneStep("open", target="telegram"),
        ),
    ),
    SceneSpec(
        key="chill_mode",
        label="Режим отдыха",
        aliases=("режим отдыха", "вечерний режим"),
        steps=(
            SceneStep("volume_set", percent=60),
            SceneStep("open", target="youtube"),
        ),
    ),
)
