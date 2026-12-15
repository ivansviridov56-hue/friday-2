"""Tests for headless runtime and logging setup."""
from __future__ import annotations

import logging
import os
import sys
import threading
import types
from pathlib import Path

from friday.app_runtime import (
    default_log_path,
    ensure_stdio,
    install_excepthook,
    prepare_runtime,
    setup_logging,
)


def _restore_logging(old_handlers: list[logging.Handler], old_level: int) -> None:
    root = logging.getLogger()
    for handler in list(root.handlers):
        root.removeHandler(handler)
        try:
            handler.close()
        except Exception:
            pass
    for handler in old_handlers:
        root.addHandler(handler)
    root.setLevel(old_level)


def test_default_log_path_lives_under_data(tmp_path: Path) -> None:
    assert default_log_path(tmp_path) == tmp_path / "data" / "friday.log"


def test_ensure_stdio_replaces_none_streams(monkeypatch) -> None:
    monkeypatch.setattr(sys, "stdout", None)
    monkeypatch.setattr(sys, "stderr", None)

    had_out, had_err = ensure_stdio()

    assert (had_out, had_err) == (False, False)
    assert sys.stdout is not None and sys.stderr is not None
    assert sys.stdout.encoding == "utf-8"
    assert sys.stdout.writable() is True
    assert sys.stdout.isatty() is False
    assert sys.stdout.write("Пятница") == len("Пятница")
    sys.stderr.write("ошибка")
    sys.stdout.flush()


def test_ensure_stdio_preserves_existing_streams(monkeypatch) -> None:
    sentinel_out = object()
    sentinel_err = object()
    monkeypatch.setattr(sys, "stdout", sentinel_out)
    monkeypatch.setattr(sys, "stderr", sentinel_err)

    assert ensure_stdio() == (True, True)
    assert sys.stdout is sentinel_out
    assert sys.stderr is sentinel_err


def test_setup_logging_writes_to_file_without_console_when_disabled(tmp_path: Path) -> None:
    root = logging.getLogger()
    old_handlers = list(root.handlers)
    old_level = root.level
    log_file = tmp_path / "logs" / "friday.log"
    try:
        active = setup_logging(log_file, include_console=False)
        assert active == log_file
        assert len(root.handlers) == 1
        logging.getLogger("test.app_runtime").info("hello headless")
        for h in root.handlers:
            h.flush()
        content = log_file.read_text(encoding="utf-8")
        assert "hello headless" in content
        assert logging.getLogger("httpx2").level == logging.WARNING
        assert logging.getLogger("faster_whisper").level == logging.WARNING
    finally:
        _restore_logging(old_handlers, old_level)


def test_setup_logging_falls_back_when_primary_path_fails(
    tmp_path: Path, monkeypatch
) -> None:
    root = logging.getLogger()
    old_handlers = list(root.handlers)
    old_level = root.level
    primary = tmp_path / "blocked" / "friday.log"
    fallback = tmp_path / "temp" / "friday.log"

    orig_open = logging.handlers.RotatingFileHandler

    def fake_handler(path: Path, **kwargs):
        if Path(path) == primary:
            raise PermissionError("blocked by policy")
        return orig_open(path, **kwargs)

    monkeypatch.setattr("friday.app_runtime.RotatingFileHandler", fake_handler)
    try:
        active = setup_logging(primary, include_console=False, fallback=fallback)
        assert active == fallback
        for h in root.handlers:
            h.flush()
        assert "blocked by policy" in fallback.read_text(encoding="utf-8")
    finally:
        _restore_logging(old_handlers, old_level)


def test_setup_logging_adds_console_handler_when_stderr_present(
    tmp_path: Path, monkeypatch
) -> None:
    import io

    buf = io.StringIO()
    monkeypatch.setattr(sys, "stderr", buf)
    root = logging.getLogger()
    old_handlers = list(root.handlers)
    old_level = root.level
    log_file = tmp_path / "friday.log"
    try:
        setup_logging(log_file, include_console=True)
        assert len(root.handlers) == 2
        logging.getLogger("test.console").info("visible line")
        for h in root.handlers:
            h.flush()
        assert "visible line" in buf.getvalue()
        assert "visible line" in log_file.read_text(encoding="utf-8")
    finally:
        _restore_logging(old_handlers, old_level)


def test_install_excepthook_logs_unhandled_exceptions(tmp_path: Path, monkeypatch) -> None:
    root = logging.getLogger()
    old_handlers = list(root.handlers)
    old_level = root.level
    old_sys_hook = sys.excepthook
    old_thread_hook = threading.excepthook
    log_file = tmp_path / "crash.log"
    try:
        setup_logging(log_file, include_console=False)
        install_excepthook()
        try:
            raise RuntimeError("boom in main")
        except RuntimeError as exc:
            sys.excepthook(type(exc), exc, exc.__traceback__)
        for h in root.handlers:
            h.flush()
        content = log_file.read_text(encoding="utf-8")
        assert "unhandled exception" in content
        assert "RuntimeError: boom in main" in content
    finally:
        sys.excepthook = old_sys_hook
        threading.excepthook = old_thread_hook
        _restore_logging(old_handlers, old_level)


def test_prepare_runtime_normalizes_cwd_and_loads_env(
    tmp_path: Path, monkeypatch
) -> None:
    project = tmp_path / "project"
    other = tmp_path / "other"
    project.mkdir()
    other.mkdir()
    monkeypatch.chdir(other)
    monkeypatch.setattr(sys, "stdout", None)
    monkeypatch.setattr(sys, "stderr", None)
    monkeypatch.setattr(sys, "excepthook", sys.excepthook)
    monkeypatch.setattr(threading, "excepthook", threading.excepthook)

    loaded_paths: list[Path] = []
    fake_dotenv = types.ModuleType("dotenv")
    fake_dotenv.load_dotenv = lambda path: loaded_paths.append(Path(path))  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "dotenv", fake_dotenv)

    root = logging.getLogger()
    old_handlers = list(root.handlers)
    old_level = root.level
    try:
        target = prepare_runtime(project, load_env=True)
        assert Path.cwd().resolve() == project.resolve()
        assert target == project.resolve() / "data" / "friday.log"
        assert target.parent.is_dir()
        assert loaded_paths == [project.resolve() / ".env"]
        assert len(root.handlers) == 1
        for h in root.handlers:
            h.flush()
        assert "runtime ready" in target.read_text(encoding="utf-8")
    finally:
        os.chdir(other)
        _restore_logging(old_handlers, old_level)
