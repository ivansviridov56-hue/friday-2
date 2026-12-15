"""Runtime setup for headless (pythonw.exe) and console launches."""
from __future__ import annotations

import io
import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOG_FILENAME = "friday.log"
MAX_LOG_BYTES = 1_000_000
BACKUP_COUNT = 2
_QUIET_LOGGERS = ("httpx2", "faster_whisper")


class _NullStream(io.TextIOBase):
    """UTF-8 sink used when pythonw.exe starts with sys.stdout/stderr as None."""

    @property
    def encoding(self) -> str:
        return "utf-8"

    def writable(self) -> bool:
        return True

    def isatty(self) -> bool:
        return False

    def write(self, s: str) -> int:
        return len(s)

    def flush(self) -> None:
        pass


def default_log_path(project_root: Path) -> Path:
    return project_root / "data" / LOG_FILENAME


def ensure_stdio() -> tuple[bool, bool]:
    """Ensure sys.stdout and sys.stderr are writable; return (had_stdout, had_stderr)."""
    had_stdout = sys.stdout is not None
    had_stderr = sys.stderr is not None
    if not had_stdout:
        sys.stdout = _NullStream()
    if not had_stderr:
        sys.stderr = _NullStream()
    return had_stdout, had_stderr


def setup_logging(
    log_file: Path,
    *,
    level: int = logging.INFO,
    include_console: bool = True,
) -> None:
    """Configure rotating file logging and optional console output."""
    log_file.parent.mkdir(parents=True, exist_ok=True)
    file_handler = RotatingFileHandler(
        log_file,
        maxBytes=MAX_LOG_BYTES,
        backupCount=BACKUP_COUNT,
        encoding="utf-8",
    )
    file_handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s:%(name)s:%(message)s")
    )
    handlers: list[logging.Handler] = [file_handler]
    if include_console and sys.stderr is not None:
        console = logging.StreamHandler(sys.stderr)
        console.setFormatter(logging.Formatter("%(levelname)s:%(name)s:%(message)s"))
        handlers.append(console)
    logging.basicConfig(level=level, handlers=handlers, force=True)
    for name in _QUIET_LOGGERS:
        logging.getLogger(name).setLevel(logging.WARNING)


def prepare_runtime(
    project_root: Path,
    *,
    log_file: Path | None = None,
    load_env: bool = True,
) -> Path:
    """Normalize cwd, stdio streams, .env and logging for desktop or console launch."""
    root = project_root.resolve()
    if Path.cwd().resolve() != root:
        os.chdir(root)
    _, had_stderr = ensure_stdio()
    target_log = log_file if log_file is not None else default_log_path(root)
    setup_logging(target_log, include_console=had_stderr)
    if load_env:
        from dotenv import load_dotenv

        load_dotenv(root / ".env")
    return target_log
