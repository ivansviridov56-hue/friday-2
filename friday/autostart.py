"""Windows HKCU Run autostart manager for Friday."""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path
from typing import Protocol

from friday.desktop_shortcut import default_project_root, resolve_pythonw

log = logging.getLogger(__name__)

RUN_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
AUTOSTART_VALUE_NAME = "Friday2"


class AutostartBackend(Protocol):
    def read_value(self, name: str) -> str | None: ...
    def write_value(self, name: str, command: str) -> None: ...
    def delete_value(self, name: str) -> bool: ...


class NullAutostartBackend:
    """No-op backend used on non-Windows platforms."""

    def read_value(self, name: str) -> str | None:
        return None

    def write_value(self, name: str, command: str) -> None:
        raise RuntimeError("Windows autostart is only supported on Windows")

    def delete_value(self, name: str) -> bool:
        return False


class Win32RegistryBackend:
    r"""Reads and writes HKCU\Software\Microsoft\Windows\CurrentVersion\Run."""

    def __init__(self, key_path: str = RUN_KEY_PATH) -> None:
        import winreg

        self._winreg = winreg
        self._key_path = key_path

    def read_value(self, name: str) -> str | None:
        try:
            with self._winreg.OpenKey(
                self._winreg.HKEY_CURRENT_USER,
                self._key_path,
                0,
                self._winreg.KEY_READ,
            ) as key:
                value, value_type = self._winreg.QueryValueEx(key, name)
        except FileNotFoundError:
            return None
        if value_type in (self._winreg.REG_SZ, self._winreg.REG_EXPAND_SZ) and isinstance(
            value, str
        ):
            return value
        return None

    def write_value(self, name: str, command: str) -> None:
        with self._winreg.CreateKeyEx(
            self._winreg.HKEY_CURRENT_USER,
            self._key_path,
            0,
            self._winreg.KEY_SET_VALUE,
        ) as key:
            self._winreg.SetValueEx(key, name, 0, self._winreg.REG_SZ, command)

    def delete_value(self, name: str) -> bool:
        try:
            with self._winreg.OpenKey(
                self._winreg.HKEY_CURRENT_USER,
                self._key_path,
                0,
                self._winreg.KEY_SET_VALUE,
            ) as key:
                self._winreg.DeleteValue(key, name)
                return True
        except FileNotFoundError:
            return False


def _default_backend() -> AutostartBackend:
    if sys.platform == "win32":
        return Win32RegistryBackend()
    return NullAutostartBackend()


def build_autostart_command(
    project_root: Path | None = None,
    *,
    pythonw: Path | None = None,
) -> str:
    """Build the quoted pythonw.exe + launch.py command stored in Run."""
    resolved_root = (
        project_root if project_root is not None else default_project_root()
    ).resolve()
    exe = pythonw if pythonw is not None else resolve_pythonw(resolved_root)
    launch_script = resolved_root / "friday" / "launch.py"
    return f'"{exe}" "{launch_script}"'


def is_autostart_enabled(
    *,
    backend: AutostartBackend | None = None,
    value_name: str = AUTOSTART_VALUE_NAME,
) -> bool:
    """Return True when Friday's HKCU Run entry is present."""
    store = backend if backend is not None else _default_backend()
    value = store.read_value(value_name)
    return bool(value and value.strip())


def set_autostart(
    enabled: bool,
    project_root: Path | None = None,
    *,
    backend: AutostartBackend | None = None,
    pythonw: Path | None = None,
    value_name: str = AUTOSTART_VALUE_NAME,
) -> bool:
    """Enable or disable Windows startup for Friday; returns the resulting state."""
    store = backend if backend is not None else _default_backend()
    if enabled:
        command = build_autostart_command(project_root, pythonw=pythonw)
        store.write_value(value_name, command)
        log.info("enabled autostart (%s = %s)", value_name, command)
        return True
    removed = store.delete_value(value_name)
    log.info("disabled autostart (%s removed=%s)", value_name, removed)
    return False


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s:%(name)s:%(message)s")
    parser = argparse.ArgumentParser(description="Manage Friday Windows autostart.")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--enable", action="store_true", help="Enable Windows autostart")
    group.add_argument("--disable", action="store_true", help="Disable Windows autostart")
    args = parser.parse_args(argv)

    if args.enable:
        set_autostart(True)
        return 0
    if args.disable:
        set_autostart(False)
        return 0
    log.info("autostart enabled=%s", is_autostart_enabled())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
