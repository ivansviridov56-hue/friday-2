"""Safe Win32 discovery and launching for apps, websites and user scenes."""

from __future__ import annotations

import logging
import os
import re
import shutil
import subprocess
import sys
import webbrowser
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any, Protocol

from friday.app_opener import is_safe_aumid, launch_apps_folder
from friday.launcher_catalog import LauncherCatalog, is_safe_exe_path, is_safe_http_url
from friday.launcher_defaults import LaunchTarget, SceneSpec
from friday.windows_actions import WindowsActions

log = logging.getLogger(__name__)

_ENV_PATTERN = re.compile(r"%([^%]+)%")
_SAFE_URI = re.compile(r"^(?:tg|steam):[A-Za-z0-9_./:-]*$")


class LauncherActions(Protocol):
    def open_target(self, key: str) -> str: ...
    def run_scene(self, key: str) -> str: ...
    def list_targets(self) -> tuple[LaunchTarget, ...]: ...
    def list_scenes(self) -> tuple[SceneSpec, ...]: ...


def _win32_only(action: str) -> str:
    log.warning("%s skipped: not on Windows", action)
    return f"Это работает только на Windows ({action})."


def expand_env_vars(raw: str, env: Mapping[str, str]) -> str:
    return _ENV_PATTERN.sub(lambda m: env.get(m.group(1), m.group(0)), raw)


def _strip_reg_path(value: str) -> str:
    cleaned = value.strip()
    if cleaned.startswith('"') and '"' in cleaned[1:]:
        cleaned = cleaned[1:].split('"', 1)[0]
    return cleaned.strip()


def _default_reg_reader(subkey: str, value_name: str) -> str | None:
    if sys.platform != "win32":
        return None
    import winreg  # type: ignore[import-not-found]

    for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(root, subkey) as handle:
                val, _kind = winreg.QueryValueEx(handle, value_name)
                if isinstance(val, str) and val.strip():
                    return _strip_reg_path(val)
        except OSError:
            continue
    return None


def _default_package_reader() -> list[str]:
    if sys.platform != "win32":
        return []
    import winreg  # type: ignore[import-not-found]

    subkey = (
        r"Software\Classes\Local Settings\Software\Microsoft\Windows"
        r"\CurrentVersion\AppModel\Repository\Packages"
    )
    names: list[str] = []
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, subkey) as handle:
            index = 0
            while True:
                try:
                    names.append(winreg.EnumKey(handle, index))
                    index += 1
                except OSError:
                    break
    except OSError:
        return []
    return names


def find_executable(
    target: LaunchTarget,
    *,
    env: Mapping[str, str] | None = None,
    which: Callable[[str], str | None] = shutil.which,
    reg_reader: Callable[[str, str], str | None] = _default_reg_reader,
    exists: Callable[[str], bool] = lambda p: Path(p).is_file(),
) -> str | None:
    """Resolve an executable path dynamically via env vars, Registry or PATH."""
    environ = os.environ if env is None else env
    for raw in target.exe_candidates:
        if "\\" not in raw and "/" not in raw and "%" not in raw:
            resolved = which(raw)
            if resolved and is_safe_exe_path(resolved):
                return resolved
            continue
        expanded = expand_env_vars(raw, environ)
        if "%" in expanded or not is_safe_exe_path(expanded):
            continue
        if exists(expanded):
            return expanded
    for subkey, value_name in target.registry_exe_keys:
        found = reg_reader(subkey, value_name)
        if found and is_safe_exe_path(found) and exists(found):
            return found
    for app_name in target.app_path_names:
        reg_path = rf"Software\Microsoft\Windows\CurrentVersion\App Paths\{app_name}"
        found = reg_reader(reg_path, "")
        if found and is_safe_exe_path(found) and exists(found):
            return found
        resolved = which(app_name)
        if resolved and is_safe_exe_path(resolved):
            return resolved
    return None


def find_store_aumid(
    prefixes: Sequence[str],
    *,
    package_reader: Callable[[], Sequence[str]] = _default_package_reader,
) -> str | None:
    """Resolve a Microsoft Store AppUserModelID from explicit AUMID or Appx packages."""
    if not prefixes:
        return None
    for prefix in prefixes:
        if "!" in prefix and is_safe_aumid(prefix):
            return prefix.strip()
    packages = list(package_reader())
    for prefix in prefixes:
        low_prefix = prefix.lower()
        for pkg in packages:
            low_pkg = pkg.lower()
            if low_pkg.startswith(low_prefix + "_") or low_pkg == low_prefix:
                parts = pkg.split("_")
                if len(parts) >= 2:
                    aumid = f"{parts[0]}_{parts[-1]}!App"
                    if is_safe_aumid(aumid):
                        return aumid
    # Fallback: match Store packages whose family name contains ".unigram" if requested
    if any("unigram" in p.lower() for p in prefixes):
        for pkg in packages:
            if ".unigram" in pkg.lower():
                parts = pkg.split("_")
                if len(parts) >= 2:
                    aumid = f"{parts[0]}_{parts[-1]}!App"
                    if is_safe_aumid(aumid):
                        return aumid
    return None


def _default_popen(cmd: Sequence[str]) -> None:
    kwargs: dict[str, Any] = {"close_fds": True}
    if sys.platform == "win32":
        kwargs["creationflags"] = (
            subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
        )
    subprocess.Popen(list(cmd), **kwargs)


def _default_open_uri(uri: str) -> bool:
    if sys.platform != "win32" or not _SAFE_URI.fullmatch(uri):
        return False
    try:
        os.startfile(uri)  # type: ignore[attr-defined]
        return True
    except OSError:
        log.warning("open_uri failed for %s", uri, exc_info=True)
        return False


def _default_open_url(url: str) -> bool:
    return bool(webbrowser.open(url))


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
