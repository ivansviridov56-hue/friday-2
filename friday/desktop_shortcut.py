"""Windows .ico generation and Desktop / Start Menu shortcut installer."""
from __future__ import annotations

import argparse
import ctypes
import logging
import os
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)

APP_NAME = "Пятница"
SHORTCUT_FILENAME = f"{APP_NAME}.lnk"
SHORTCUT_DESCRIPTION = "Голосовой ассистент Пятница"
ICON_FILENAME = "friday.ico"
ICO_SIZES: tuple[tuple[int, int], ...] = (
    (16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256),
)

_CSIDL_PROGRAMS = 0x0002
_CSIDL_DESKTOPDIRECTORY = 0x0010
_MAX_PATH = 260
_CREATE_SHORTCUT_PS = (
    "$ws = New-Object -ComObject WScript.Shell; "
    "$s = $ws.CreateShortcut($env:FRIDAY_LNK_PATH); "
    "$s.TargetPath = $env:FRIDAY_LNK_TARGET; "
    "$s.Arguments = $env:FRIDAY_LNK_ARGS; "
    "$s.WorkingDirectory = $env:FRIDAY_LNK_WORKDIR; "
    "$s.IconLocation = $env:FRIDAY_LNK_ICON; "
    "$s.Description = $env:FRIDAY_LNK_DESC; "
    "$s.Save()"
)


@dataclass(frozen=True)
class ShortcutSpec:
    lnk_path: Path
    target: Path
    arguments: str
    working_dir: Path
    icon_path: Path
    description: str = SHORTCUT_DESCRIPTION


@dataclass(frozen=True)
class ShortcutResult:
    icon_path: Path
    desktop_path: Path | None = None
    start_menu_path: Path | None = None
    errors: tuple[str, ...] = ()

    @property
    def ok(self) -> bool:
        return not self.errors


ShortcutWriter = Callable[[ShortcutSpec], None]
FolderResolver = Callable[[], tuple[Path, Path]]
IconRenderer = Callable[[], Any]


def default_project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def default_icon_path(project_root: Path) -> Path:
    return project_root / "data" / ICON_FILENAME


def resolve_pythonw(project_root: Path, *, executable: Path | None = None) -> Path:
    """Find pythonw.exe for headless desktop launches, falling back to current Python."""
    exe = Path(executable) if executable is not None else Path(sys.executable)
    venv_pythonw = project_root / ".venv" / "Scripts" / "pythonw.exe"
    candidates = [
        venv_pythonw,
        exe.with_name("pythonw.exe"),
        exe,
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return venv_pythonw if sys.platform == "win32" else exe


def _win32_special_folder(csidl: int) -> Path | None:
    if sys.platform != "win32":
        return None
    try:
        buf = ctypes.create_unicode_buffer(_MAX_PATH)
        hr = ctypes.windll.shell32.SHGetFolderPathW(0, csidl, 0, 0, buf)
        if hr == 0 and buf.value:
            return Path(buf.value)
    except Exception:
        log.debug("SHGetFolderPathW(%#x) failed", csidl, exc_info=True)
    return None


def resolve_shortcut_folders() -> tuple[Path, Path]:
    """Return (desktop_dir, start_menu_programs_dir) for the current user."""
    desktop = _win32_special_folder(_CSIDL_DESKTOPDIRECTORY) or (Path.home() / "Desktop")
    programs = _win32_special_folder(_CSIDL_PROGRAMS)
    if programs is None:
        appdata = os.environ.get("APPDATA")
        base = Path(appdata) if appdata else Path.home() / "AppData" / "Roaming"
        programs = base / "Microsoft" / "Windows" / "Start Menu" / "Programs"
    return desktop, programs


def shortcut_paths(
    folder_resolver: FolderResolver = resolve_shortcut_folders,
) -> tuple[Path, Path]:
    desktop_dir, programs_dir = folder_resolver()
    return desktop_dir / SHORTCUT_FILENAME, programs_dir / SHORTCUT_FILENAME


def ensure_app_icon(
    project_root: Path | None = None,
    *,
    overwrite: bool = False,
    renderer: IconRenderer | None = None,
) -> Path:
    """Render data/friday.ico from the tray icon artwork if missing or forced."""
    root = (project_root if project_root is not None else default_project_root()).resolve()
    ico_path = default_icon_path(root)
    if not overwrite and ico_path.is_file() and ico_path.stat().st_size > 0:
        return ico_path

    ico_path.parent.mkdir(parents=True, exist_ok=True)
    if renderer is not None:
        image = renderer()
    else:
        from friday.tray_icon import make_tray_icon

        image = make_tray_icon(size=256)
    image.save(ico_path, format="ICO", sizes=list(ICO_SIZES))
    log.info("generated app icon at %s", ico_path)
    return ico_path


def write_windows_shortcut(spec: ShortcutSpec) -> None:
    """Create or overwrite a Windows .lnk file via WScript.Shell (no console flash)."""
    if sys.platform != "win32":
        raise RuntimeError("Windows shortcuts can only be created on Windows")
    spec.lnk_path.parent.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env.update({
        "FRIDAY_LNK_PATH": str(spec.lnk_path),
        "FRIDAY_LNK_TARGET": str(spec.target),
        "FRIDAY_LNK_ARGS": spec.arguments,
        "FRIDAY_LNK_WORKDIR": str(spec.working_dir),
        "FRIDAY_LNK_ICON": f"{spec.icon_path},0",
        "FRIDAY_LNK_DESC": spec.description,
    })
    proc = subprocess.run(
        [
            "powershell.exe", "-NoProfile", "-NonInteractive",
            "-ExecutionPolicy", "Bypass", "-Command", _CREATE_SHORTCUT_PS,
        ],
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        timeout=15,
    )
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip() or f"exit code {proc.returncode}"
        raise OSError(f"shortcut creation failed for {spec.lnk_path}: {detail}")


def build_shortcut_spec(
    lnk_path: Path,
    project_root: Path,
    icon_path: Path,
    *,
    pythonw: Path | None = None,
) -> ShortcutSpec:
    target = pythonw if pythonw is not None else resolve_pythonw(project_root)
    launch_script = project_root / "friday" / "launch.py"
    return ShortcutSpec(
        lnk_path=lnk_path,
        target=target,
        arguments=f'"{launch_script}"',
        working_dir=project_root,
        icon_path=icon_path,
    )


def install_shortcuts(
    project_root: Path | None = None,
    *,
    desktop: bool = True,
    start_menu: bool = True,
    overwrite_icon: bool = False,
    folder_resolver: FolderResolver = resolve_shortcut_folders,
    writer: ShortcutWriter = write_windows_shortcut,
    renderer: IconRenderer | None = None,
    pythonw: Path | None = None,
) -> ShortcutResult:
    """Create Desktop and/or Start Menu shortcuts for Friday."""
    root = (project_root if project_root is not None else default_project_root()).resolve()
    icon_path = ensure_app_icon(root, overwrite=overwrite_icon, renderer=renderer)
    desktop_lnk, programs_lnk = shortcut_paths(folder_resolver)

    created_desktop: Path | None = None
    created_start_menu: Path | None = None
    errors: list[str] = []
    targets: list[tuple[str, Path]] = []
    if desktop:
        targets.append(("desktop", desktop_lnk))
    if start_menu:
        targets.append(("start_menu", programs_lnk))

    for kind, lnk in targets:
        spec = build_shortcut_spec(lnk, root, icon_path, pythonw=pythonw)
        try:
            writer(spec)
        except Exception as exc:
            log.warning("could not create %s shortcut at %s: %s", kind, lnk, exc)
            errors.append(f"{kind}: {exc}")
            continue
        log.info("created %s shortcut at %s", kind, lnk)
        if kind == "desktop":
            created_desktop = lnk
        else:
            created_start_menu = lnk

    return ShortcutResult(
        icon_path=icon_path,
        desktop_path=created_desktop,
        start_menu_path=created_start_menu,
        errors=tuple(errors),
    )


def remove_shortcuts(
    *,
    desktop: bool = True,
    start_menu: bool = True,
    folder_resolver: FolderResolver = resolve_shortcut_folders,
) -> list[Path]:
    """Delete installed Friday .lnk shortcuts if present; return removed paths."""
    desktop_lnk, programs_lnk = shortcut_paths(folder_resolver)
    removed: list[Path] = []
    for enabled, lnk in ((desktop, desktop_lnk), (start_menu, programs_lnk)):
        if enabled and lnk.exists():
            lnk.unlink()
            removed.append(lnk)
            log.info("removed shortcut %s", lnk)
    return removed


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s:%(name)s:%(message)s")
    parser = argparse.ArgumentParser(description="Install Friday desktop shortcuts.")
    parser.add_argument("--desktop-only", action="store_true", help="Only create Desktop shortcut")
    parser.add_argument("--start-menu-only", action="store_true", help="Only create Start Menu shortcut")
    parser.add_argument("--refresh-icon", action="store_true", help="Regenerate data/friday.ico")
    parser.add_argument("--remove", action="store_true", help="Remove installed shortcuts")
    args = parser.parse_args(argv)

    desktop = not args.start_menu_only
    start_menu = not args.desktop_only
    if args.remove:
        remove_shortcuts(desktop=desktop, start_menu=start_menu)
        return 0

    result = install_shortcuts(desktop=desktop, start_menu=start_menu, overwrite_icon=args.refresh_icon)
    if not result.ok:
        log.error("shortcut installation finished with errors: %s", "; ".join(result.errors))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
