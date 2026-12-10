"""Safe Win32 launching for apps, websites and user scenes."""

from __future__ import annotations

import logging
import sys
from collections.abc import Callable, Sequence
from typing import Any, Protocol

from friday.app_opener import launch_apps_folder
from friday.launcher_catalog import LauncherCatalog, is_safe_http_url
from friday.launcher_defaults import LaunchTarget, SceneSpec
from friday.launcher_lookup import (  # noqa: F401  (re-exported for existing imports)
    _SAFE_URI,
    _default_open_uri,
    _default_open_url,
    _default_package_reader,
    _default_popen,
    _default_reg_reader,
    _win32_only,
    expand_env_vars,
    find_executable,
    find_store_aumid,
)
from friday.windows_actions import WindowsActions

log = logging.getLogger(__name__)


class LauncherActions(Protocol):
    def open_target(self, key: str) -> str: ...
    def run_scene(self, key: str) -> str: ...
    def list_targets(self) -> tuple[LaunchTarget, ...]: ...
    def list_scenes(self) -> tuple[SceneSpec, ...]: ...




class Win32LauncherActions:
    """Launch allowed apps, websites (preferring Yandex Browser) and scenes."""

    def __init__(
        self,
        catalog: LauncherCatalog,
        *,
        windows: WindowsActions | None = None,
        music: Any | None = None,
        popen: Callable[[Sequence[str]], None] | None = None,
        open_url: Callable[[str], bool] | None = None,
        open_aumid: Callable[[str], bool] | None = None,
        open_uri: Callable[[str], bool] | None = None,
        find_exe: Callable[[LaunchTarget], str | None] | None = None,
        find_aumid: Callable[[Sequence[str]], str | None] | None = None,
        platform: str | None = None,
    ) -> None:
        self._catalog = catalog
        self._windows = windows
        self._music = music
        self._has_fake_runner = any(
            fn is not None for fn in (popen, open_url, open_aumid, open_uri)
        )
        self._popen = _default_popen if popen is None else popen
        self._open_url = _default_open_url if open_url is None else open_url
        self._open_aumid = launch_apps_folder if open_aumid is None else open_aumid
        self._open_uri = _default_open_uri if open_uri is None else open_uri
        self._find_exe = find_executable if find_exe is None else find_exe
        self._find_aumid = find_store_aumid if find_aumid is None else find_aumid
        self._platform = sys.platform if platform is None else platform

    def _can_run(self) -> bool:
        return self._platform == "win32" or self._has_fake_runner

    def list_targets(self) -> tuple[LaunchTarget, ...]:
        return self._catalog.targets()

    def list_scenes(self) -> tuple[SceneSpec, ...]:
        return self._catalog.scenes()

    def open_target(self, key: str) -> str:
        target = self._catalog.get_target(key) or self._catalog.resolve_target(key)
        if target is None:
            return "Не знаю такого приложения или сайта."
        if not self._can_run():
            return _win32_only("open_target")
        if target.kind == "site" and target.url:
            return self._open_site(target)
        return self._open_app(target)

    def _open_site(self, target: LaunchTarget) -> str:
        assert target.url is not None
        if not is_safe_http_url(target.url):
            return "Небезопасная ссылка."
        if target.prefer_browser:
            browser = self._catalog.get_target(target.prefer_browser)
            if browser is not None:
                browser_exe = self._find_exe(browser)
                if browser_exe:
                    try:
                        self._popen([browser_exe, target.url])
                        suffix = (
                            "Яндекс Браузере"
                            if browser.key == "yandex_browser"
                            else browser.label
                        )
                        return f"Открываю {target.label} в {suffix}."
                    except OSError:
                        log.warning("browser launch failed for %s", target.key, exc_info=True)
        if self._open_url(target.url):
            return f"Открываю {target.label}."
        return f"Не получилось открыть {target.label}."

    def _open_app(self, target: LaunchTarget) -> str:
        exe = self._find_exe(target)
        if exe:
            try:
                self._popen([exe])
                return f"Запускаю {target.label}."
            except OSError:
                log.warning("exe launch failed for %s", target.key, exc_info=True)
        aumid = self._find_aumid(target.aumid_prefixes)
        if aumid and self._open_aumid(aumid):
            return f"Запускаю {target.label}."
        if target.uri and self._open_uri(target.uri):
            return f"Запускаю {target.label}."
        return f"Не нашла {target.label} на компьютере."

    def run_scene(self, key: str) -> str:
        scene = self._catalog.get_scene(key) or self._catalog.resolve_scene(key)
        if scene is None:
            return "Не знаю такой сцены."
        if not self._can_run():
            return _win32_only("run_scene")
        if not scene.steps:
            return f"Сцена {scene.label} пока не настроена."
        summary: list[str] = []
        for step in scene.steps:
            if step.kind == "music_pause" and self._music is not None:
                try:
                    pause_reply = str(self._music.pause() or "")
                    if "пауз" in pause_reply.lower():
                        summary.append("ставлю музыку на паузу")
                except Exception:
                    log.warning("scene music_pause failed", exc_info=True)
            elif step.kind == "volume_set" and self._windows is not None:
                try:
                    self._windows.volume_set(step.percent)
                    summary.append(f"громкость {step.percent}%")
                except Exception:
                    log.warning("scene volume_set failed", exc_info=True)
            elif step.kind == "open" and step.target:
                reply = self.open_target(step.target)
                target = self._catalog.get_target(step.target) or self._catalog.resolve_target(step.target)
                label = target.label if target is not None else step.target
                if reply.startswith(("Запускаю", "Открываю")):
                    summary.append(f"открываю {label}")
                else:
                    summary.append(f"не удалось открыть {label}")
        if not summary:
            if all(step.kind == "music_pause" for step in scene.steps):
                return f"Включаю {scene.label}: музыка не запущена."
            return f"Не удалось выполнить шаги сцены {scene.label}."
        return f"Включаю {scene.label}: {', '.join(summary)}."
