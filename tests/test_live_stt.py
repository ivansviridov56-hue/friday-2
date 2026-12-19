import sys
import threading
from unittest.mock import Mock

import numpy as np
import pytest

from friday import live_stt as live

AUDIO = np.ones(16000, dtype=np.float32)


@pytest.fixture
def engines(monkeypatch):
    whisper, giga = Mock(), Mock()
    monkeypatch.setattr(live, "SpeechToText", whisper)
    monkeypatch.setattr(live, "GigaWorker", giga)
    monkeypatch.setattr(live, "installed", lambda: True)
    return whisper, giga


def test_auto_reuses_worker_and_skips_empty_input(engines):
    whisper, giga = engines
    stt = live.LiveSTT(None, threading.Event())
    stt.warm_up()
    assert stt.transcribe(AUDIO[:0]) == ""
    assert stt.transcribe(AUDIO) is giga.return_value.transcribe.return_value
    stt.close()
    giga.assert_called_once()
    giga.return_value.transcribe.assert_called_once()
    giga.return_value.close.assert_called_once()
    whisper.assert_not_called()


@pytest.mark.parametrize("engine,available", [("whisper", True), (None, False)])
def test_original_engine(engines, monkeypatch, engine, available):
    whisper, giga = engines
    monkeypatch.setattr(live, "installed", lambda: available)
    stt = live.LiveSTT(engine, threading.Event())
    stt.warm_up()
    whisper.return_value.warm_up.assert_called_once()
    giga.assert_not_called()


@pytest.mark.parametrize("stage", ["warm_up", "transcribe"])
def test_failure_falls_back_once(engines, stage):
    whisper, giga = engines
    getattr(giga.return_value, stage).side_effect = TimeoutError()
    stt = live.LiveSTT("gigaam", threading.Event())
    stt.warm_up()
    for _ in range(2):
        assert stt.transcribe(AUDIO) is whisper.return_value.transcribe.return_value
    assert whisper.return_value.transcribe.call_args.args[0] is AUDIO
    whisper.assert_called_once()
    giga.return_value.close.assert_called_once()


def test_stop_does_not_load_fallback(engines):
    whisper, giga = engines
    stop = threading.Event()
    stt = live.LiveSTT(None, stop)
    giga.return_value.warm_up.side_effect = stop.set
    stt.warm_up()
    stop.set()
    assert stt.transcribe(AUDIO) == ""
    stt.close()
    whisper.assert_not_called()


def test_real_pipe(monkeypatch):
    code = """
from friday import live_stt
class Model:
    def transcribe(self, a):
        assert a.dtype.name == 'float32'
        return 'Привет' if a.sum() == 16000 else ''
live_stt.serve(Model())
"""
    monkeypatch.setattr(live, "COMMAND", [sys.executable, "-c", code])
    worker = live.GigaWorker(threading.Event())
    try:
        worker.warm_up()
        assert worker.transcribe(AUDIO) == "Привет"
        assert worker.transcribe(AUDIO * 0) == ""
    finally:
        worker.close()
    assert worker.process.poll() is not None


@pytest.mark.parametrize("code", ["raise SystemExit(1)", "import time; time.sleep(20)"])
def test_dead_or_stalled_child(monkeypatch, code):
    monkeypatch.setattr(live, "COMMAND", [sys.executable, "-c", code])
    monkeypatch.setattr(live, "START_TIMEOUT", 0.5)
    worker = live.GigaWorker(threading.Event())
    try:
        with pytest.raises((RuntimeError, TimeoutError)):
            worker.warm_up()
    finally:
        worker.close()
    assert worker.process.poll() is not None


def test_auto_requires_complete_cache(tmp_path, monkeypatch):
    python = tmp_path / "python.exe"
    python.touch()
    monkeypatch.setattr(live, "PYTHON", python)
    monkeypatch.setattr(live.Path, "home", lambda: tmp_path)
    cache = tmp_path / ".cache" / "gigaam"
    cache.mkdir(parents=True)
    for suffix in (".ckpt", "_raw_tokenizer.model", "_e2e_tokenizer.model"):
        assert not live.installed()
        (cache / ("v4_rnnt" + suffix)).touch()
    assert live.installed()


def test_cancel_during_startup_does_not_start_whisper(engines):
    whisper, giga = engines
    stop = threading.Event()

    def cancel():
        stop.set()
        raise TimeoutError

    giga.return_value.warm_up.side_effect = cancel
    live.LiveSTT("gigaam", stop).warm_up()
    giga.return_value.close.assert_called_once()
    whisper.assert_not_called()
