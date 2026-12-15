"""Tests for Windows .ico generation and Desktop/Start Menu shortcut installer."""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image

from friday.desktop_shortcut import (
    SHORTCUT_FILENAME,
    ShortcutSpec,
    build_shortcut_spec,
    default_icon_path,
    ensure_app_icon,
    install_shortcuts,
    remove_shortcuts,
    resolve_pythonw,
    shortcut_paths,
)


def test_ensure_app_icon_writes_valid_multi_size_ico(tmp_path: Path) -> None:
    ico = ensure_app_icon(tmp_path)
    assert ico == default_icon_path(tmp_path)
    assert ico.is_file()
    raw = ico.read_bytes()
    assert raw[:4] == b"\x00\x00\x01\x00"

    with Image.open(ico) as img:
        assert img.format == "ICO"
        assert (256, 256) in img.info.get("sizes", set())


def test_ensure_app_icon_skips_regeneration_unless_overwrite(tmp_path: Path) -> None:
    ico = default_icon_path(tmp_path)
    ico.parent.mkdir(parents=True)
    ico.write_bytes(b"custom-ico")

    calls = 0

    def fake_renderer():
        nonlocal calls
        calls += 1
        return Image.new("RGBA", (64, 64), (10, 20, 30, 255))

    assert ensure_app_icon(tmp_path, renderer=fake_renderer) == ico
    assert calls == 0
    assert ico.read_bytes() == b"custom-ico"

    ensure_app_icon(tmp_path, overwrite=True, renderer=fake_renderer)
    assert calls == 1
    assert ico.read_bytes()[:4] == b"\x00\x00\x01\x00"


def test_resolve_pythonw_prefers_sibling_then_venv(tmp_path: Path) -> None:
    venv_scripts = tmp_path / ".venv" / "Scripts"
    venv_scripts.mkdir(parents=True)
    venv_python = venv_scripts / "python.exe"
    venv_pythonw = venv_scripts / "pythonw.exe"
    venv_python.write_text("", encoding="utf-8")
    venv_pythonw.write_text("", encoding="utf-8")

    assert resolve_pythonw(tmp_path, executable=venv_python) == venv_pythonw

    other_exe = tmp_path / "other" / "python.exe"
    other_exe.parent.mkdir()
    other_exe.write_text("", encoding="utf-8")
    assert resolve_pythonw(tmp_path, executable=other_exe) == venv_pythonw

    other_pythonw = other_exe.with_name("pythonw.exe")
    other_pythonw.write_text("", encoding="utf-8")
    assert resolve_pythonw(tmp_path, executable=other_exe) == venv_pythonw

    no_venv_root = tmp_path / "no_venv"
    no_venv_root.mkdir()
    assert resolve_pythonw(no_venv_root, executable=other_exe) == other_pythonw


def test_install_shortcuts_writes_both_and_quotes_launch_script(tmp_path: Path) -> None:
    project = tmp_path / "Friday 2"
    (project / "friday").mkdir(parents=True)
    (project / "friday" / "launch.py").write_text("", encoding="utf-8")
    pythonw = project / ".venv" / "Scripts" / "pythonw.exe"
    pythonw.parent.mkdir(parents=True)
    pythonw.write_text("", encoding="utf-8")

    desktop = tmp_path / "Desktop"
    programs = tmp_path / "Programs"
    written: list[ShortcutSpec] = []

    def fake_writer(spec: ShortcutSpec) -> None:
        written.append(spec)
        spec.lnk_path.parent.mkdir(parents=True, exist_ok=True)
        spec.lnk_path.write_text("lnk", encoding="utf-8")

    result = install_shortcuts(
        project,
        folder_resolver=lambda: (desktop, programs),
        writer=fake_writer,
        renderer=lambda: Image.new("RGBA", (64, 64), (10, 20, 30, 255)),
        pythonw=pythonw,
    )

    assert result.ok is True
    assert result.desktop_path == desktop / SHORTCUT_FILENAME
    assert result.start_menu_path == programs / SHORTCUT_FILENAME
    assert len(written) == 2
    for spec in written:
        assert spec.target == pythonw
        assert spec.working_dir == project.resolve()
        assert spec.icon_path == result.icon_path
        assert spec.arguments == f'"{project.resolve() / "friday" / "launch.py"}"'


def test_install_shortcuts_collects_errors_without_aborting_other_target(
    tmp_path: Path,
) -> None:
    project = tmp_path / "proj"
    project.mkdir()
    desktop = tmp_path / "Desktop"
    programs = tmp_path / "Programs"

    def partial_fail_writer(spec: ShortcutSpec) -> None:
        if spec.lnk_path.parent == desktop:
            raise PermissionError("Controlled folder access")
        spec.lnk_path.parent.mkdir(parents=True, exist_ok=True)
        spec.lnk_path.write_text("ok", encoding="utf-8")

    result = install_shortcuts(
        project,
        folder_resolver=lambda: (desktop, programs),
        writer=partial_fail_writer,
        renderer=lambda: Image.new("RGBA", (64, 64), (10, 20, 30, 255)),
    )

    assert result.ok is False
    assert result.desktop_path is None
    assert result.start_menu_path == programs / SHORTCUT_FILENAME
    assert len(result.errors) == 1
    assert "desktop:" in result.errors[0]


def test_remove_shortcuts_deletes_existing_files_only(tmp_path: Path) -> None:
    desktop = tmp_path / "Desktop"
    programs = tmp_path / "Programs"
    desktop.mkdir()
    desktop_lnk, programs_lnk = shortcut_paths(lambda: (desktop, programs))
    desktop_lnk.write_text("lnk", encoding="utf-8")

    removed = remove_shortcuts(folder_resolver=lambda: (desktop, programs))
    assert removed == [desktop_lnk]
    assert not desktop_lnk.exists()
    assert not programs_lnk.exists()


def test_build_shortcut_spec_resolves_launch_path(tmp_path: Path) -> None:
    spec = build_shortcut_spec(
        tmp_path / "Пятница.lnk",
        tmp_path,
        tmp_path / "data" / "friday.ico",
        pythonw=tmp_path / "pythonw.exe",
    )
    assert spec.arguments == f'"{tmp_path / "friday" / "launch.py"}"'
