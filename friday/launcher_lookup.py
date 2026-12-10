"""Windows lookup helpers for the launcher: env, registry, packages, executables."""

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
from typing import Any

from friday.app_opener import is_safe_aumid
from friday.launcher_parse import is_safe_exe_path
from friday.launcher_defaults import LaunchTarget

log = logging.getLogger(__name__)

_ENV_PATTERN = re.compile(r"%([^%]+)%")
_SAFE_URI = re.compile(r"^(?:tg|steam):[A-Za-z0-9_./:-]*$")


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
