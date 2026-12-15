"""Tests for Windows HKCU Run autostart manager."""
from __future__ import annotations

from pathlib import Path

from friday.autostart import (
    AUTOSTART_VALUE_NAME,
    NullAutostartBackend,
    build_autostart_command,
    is_autostart_enabled,
    set_autostart,
)


class _FakeRegistryBackend:
    def __init__(self) -> None:
        self.values: dict[str, str] = {}

    def read_value(self, name: str) -> str | None:
        return self.values.get(name)

    def write_value(self, name: str, command: str) -> None:
        self.values[name] = command

    def delete_value(self, name: str) -> bool:
        return self.values.pop(name, None) is not None


def test_build_autostart_command_quotes_pythonw_and_launch_script(tmp_path: Path) -> None:
    project = tmp_path / "Friday 2"
    pythonw = project / ".venv" / "Scripts" / "pythonw.exe"
    pythonw.parent.mkdir(parents=True)
    pythonw.write_text("", encoding="utf-8")

    cmd = build_autostart_command(project)
    launch = project.resolve() / "friday" / "launch.py"
    assert cmd == f'"{pythonw}" "{launch}"'


def test_enable_and_disable_autostart_round_trip(tmp_path: Path) -> None:
    backend = _FakeRegistryBackend()
    pythonw = tmp_path / ".venv" / "Scripts" / "pythonw.exe"
    pythonw.parent.mkdir(parents=True)
    pythonw.write_text("", encoding="utf-8")

    assert is_autostart_enabled(backend=backend) is False

    assert set_autostart(True, tmp_path, backend=backend) is True
    assert is_autostart_enabled(backend=backend) is True
    assert AUTOSTART_VALUE_NAME in backend.values
    assert str(pythonw) in backend.values[AUTOSTART_VALUE_NAME]
    assert str(tmp_path.resolve() / "friday" / "launch.py") in backend.values[AUTOSTART_VALUE_NAME]

    assert set_autostart(False, tmp_path, backend=backend) is False
    assert is_autostart_enabled(backend=backend) is False
    assert AUTOSTART_VALUE_NAME not in backend.values

    # Disabling again when already absent stays safe and False.
    assert set_autostart(False, tmp_path, backend=backend) is False


def test_blank_registry_value_counts_as_disabled() -> None:
    backend = _FakeRegistryBackend()
    backend.values[AUTOSTART_VALUE_NAME] = "   "
    assert is_autostart_enabled(backend=backend) is False


def test_null_autostart_backend_reports_disabled() -> None:
    backend = NullAutostartBackend()
    assert backend.read_value(AUTOSTART_VALUE_NAME) is None
    assert backend.delete_value(AUTOSTART_VALUE_NAME) is False
    try:
        backend.write_value(AUTOSTART_VALUE_NAME, "cmd")
    except RuntimeError:
        pass
    else:
        raise AssertionError("expected RuntimeError on NullAutostartBackend.write_value")
