"""Runtime setup for headless (pythonw.exe) and console launches."""
from __future__ import annotations

import io
import logging
import os
import sys
import tempfile
import threading
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOG_FILENAME = "friday.log"
MAX_LOG_BYTES = 1_000_000
BACKUP_COUNT = 2
_QUIET_LOGGERS = ("httpx2", "faster_whisper")

log = logging.getLogger(__name__)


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


def fallback_log_path() -> Path:
    return Path(tempfile.gettempdir()) / "Friday2" / LOG_FILENAME


def ensure_stdio() -> tuple[bool, bool]:
    """Ensure sys.stdout and sys.stderr are writable; return (had_stdout, had_stderr)."""
    had_stdout = sys.stdout is not None
    had_stderr = sys.stderr is not None
    if not had_stdout:
        sys.stdout = _NullStream()
    if not had_stderr:
        sys.stderr = _NullStream()
    return had_stdout, had_stderr


def _open_file_handler(path: Path) -> RotatingFileHandler:
    path.parent.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(
        path,
        maxBytes=MAX_LOG_BYTES,
        backupCount=BACKUP_COUNT,
        encoding="utf-8",
    )
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s:%(name)s:%(message)s")
    )
    return handler


def setup_logging(
    log_file: Path,
    *,
    level: int = logging.INFO,
    include_console: bool = True,
    fallback: Path | None = None,
) -> Path | None:
    """Configure rotating file logging (with temp fallback) and optional console output."""
    handlers: list[logging.Handler] = []
    active_path: Path | None = None
    fallback_error: OSError | None = None

    try:
        handlers.append(_open_file_handler(log_file))
        active_path = log_file
    except OSError as exc:
        fallback_error = exc
        alt = fallback if fallback is not None else fallback_log_path()
        try:
            handlers.append(_open_file_handler(alt))
            active_path = alt
        except OSError:
            active_path = None

    if include_console and sys.stderr is not None:
        console = logging.StreamHandler(sys.stderr)
        console.setFormatter(logging.Formatter("%(levelname)s:%(name)s:%(message)s"))
        handlers.append(console)
    if not handlers:
        handlers.append(logging.NullHandler())

    logging.basicConfig(level=level, handlers=handlers, force=True)
    for name in _QUIET_LOGGERS:
        logging.getLogger(name).setLevel(logging.WARNING)
    if fallback_error is not None and active_path is not None:
        log.warning(
            "could not write log to %s (%s); using %s",
            log_file,
            fallback_error,
            active_path,
        )
    return active_path


def install_excepthook() -> None:
    """Route unhandled main/thread exceptions to logging so headless crashes leave a trace."""
    prev_sys_hook = sys.excepthook

    def _sys_hook(exc_type, exc_value, exc_tb) -> None:
        if issubclass(exc_type, KeyboardInterrupt):
            prev_sys_hook(exc_type, exc_value, exc_tb)
            return
        log.critical("unhandled exception", exc_info=(exc_type, exc_value, exc_tb))

    def _thread_hook(args: threading.ExceptHookArgs) -> None:
        if args.exc_type is not None and issubclass(args.exc_type, SystemExit):
            return
        name = args.thread.name if args.thread is not None else "unknown"
        log.critical(
            "unhandled thread exception (%s)",
            name,
            exc_info=(args.exc_type, args.exc_value, args.exc_traceback),
        )

    sys.excepthook = _sys_hook
    threading.excepthook = _thread_hook


def prepare_runtime(
    project_root: Path,
    *,
    log_file: Path | None = None,
    load_env: bool = True,
) -> Path:
    """Normalize cwd, stdio streams, .env, logging and crash hooks for launch."""
    root = project_root.resolve()
    if Path.cwd().resolve() != root:
        os.chdir(root)
    _, had_stderr = ensure_stdio()
    target_log = log_file if log_file is not None else default_log_path(root)
    active_log = setup_logging(target_log, include_console=had_stderr)
    install_excepthook()
    if load_env:
        from dotenv import load_dotenv

        load_dotenv(root / ".env")
    log.info("runtime ready (pid=%s, cwd=%s)", os.getpid(), root)
    return active_log if active_log is not None else target_log
