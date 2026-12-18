"""The startup probe must not need models or Windows for its orchestration tests."""
import io
import sys
from unittest.mock import Mock

import pytest

from friday import startup_memory as probe


def test_measure_signed_changes():
    samples = iter([(10, 7), (15, 11), (13, 12)])
    out = io.StringIO()
    assert probe.measure([("a", lambda: None), ("b", lambda: None)], out,
                         lambda: next(samples)) == 0
    assert "15.00 (+5.00)" in out.getvalue()
    assert "13.00 (-2.00)" in out.getvalue()
    assert "12.00 (+1.00)" in out.getvalue()


def test_failure_keeps_partial_report_without_exception_details():
    out = io.StringIO()
    later = Mock()
    steps = [("first", Mock(side_effect=ValueError("private"))), ("later", later)]
    assert probe.measure(steps, out, lambda: (1, 2)) == 1
    assert "first" in out.getvalue() and "ValueError" in out.getvalue()
    assert "private" not in out.getvalue()
    later.assert_not_called()


@pytest.mark.parametrize("engine", ["edge", "silero"])
def test_serial_model_order_and_engine_selection(engine, monkeypatch):
    from friday import stt, tts_silero
    calls = Mock()
    monkeypatch.setattr(stt, "SpeechToText", calls.stt)
    monkeypatch.setattr(tts_silero, "SileroVoice", calls.tts)
    monkeypatch.setattr(probe, "import_module", calls.load)
    monkeypatch.setattr(probe, "load_config", lambda: engine)
    for _, action in probe.stages():
        action()
    calls.stt.return_value._get_model.assert_called_once()
    calls.stt.return_value.warm_up.assert_called_once()
    assert calls.tts.call_count == int(engine == "silero")
    imports = [c.args[0] for c in calls.load.call_args_list]
    assert ("torch" in imports) == (engine == "silero")
    if engine == "silero":
        assert imports.index("torch") < imports.index("silero")
        calls.tts.return_value._get_model.assert_called_once()
        calls.tts.return_value.synthesize.assert_called_once()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows process counters")
def test_real_windows_memory():
    working, private = probe.memory()
    assert working > 0 and private > 0


def test_repeated_voice_uses_same_models_and_audio(monkeypatch):
    from friday import stt, tts_silero
    calls = Mock()
    monkeypatch.setattr(stt, "SpeechToText", calls.stt)
    monkeypatch.setattr(tts_silero, "SileroVoice", calls.tts)
    monkeypatch.setattr(probe, "import_module", calls.load)
    monkeypatch.setattr(probe, "load_config", lambda: "silero")
    monkeypatch.setattr(probe, "decode", lambda wav: "fixed audio")
    monkeypatch.setattr(probe, "time", calls.clock)
    monkeypatch.setattr(probe, "gc", calls.gc)
    for _, action in probe.stages(3):
        action()
    calls.stt.assert_called_once()
    calls.tts.assert_called_once()
    assert calls.tts.return_value.synthesize.call_count == 4
    transcribe = calls.stt.return_value.transcribe
    assert transcribe.call_count == 3
    assert all(c.args == ("fixed audio",) for c in transcribe.call_args_list)
    assert calls.gc.collect.call_count == 2
    assert calls.clock.sleep.call_count == 2


def test_gpu_missing_is_not_zero(monkeypatch):
    out = io.StringIO()
    gpu = iter([None, 0, 3.25])
    steps = [("one", lambda: None), ("two", lambda: None)]
    assert probe.measure(steps, out, lambda: (1, 2), lambda: next(gpu)) == 0
    assert [row.split(" | ")[-1] for row in out.getvalue().splitlines()] == [
        "н/д", "0.00", "3.25"
    ]


def test_gpu_query_matches_only_current_pid_and_handles_unavailable(monkeypatch):
    run = Mock()
    monkeypatch.setattr(probe.subprocess, "run", run)
    run.return_value.stdout = b"1048576\r\n524288\r\n"
    assert probe.gpu_memory() == 1.5
    assert f"pid_{probe.os.getpid()}_" in run.call_args.args[0][-1]
    run.return_value.stdout = b""
    assert probe.gpu_memory() is None
    run.side_effect = OSError
    assert probe.gpu_memory() is None


def test_repeated_edge_uses_silence_without_loading_silero(monkeypatch):
    from friday import stt

    calls = Mock()
    monkeypatch.setattr(stt, "SpeechToText", calls.stt)
    monkeypatch.setattr(probe, "import_module", calls.load)
    monkeypatch.setattr(probe, "load_config", lambda: "edge")
    monkeypatch.setattr(probe, "time", calls.clock)
    monkeypatch.setattr(probe, "gc", calls.gc)
    out = io.StringIO()
    assert probe.measure(probe.stages(2), out, lambda: (1, 2)) == 0
    assert calls.stt.return_value.warm_up.call_count == 3
    assert "Whisper на тишине 2" in out.getvalue()
    assert "Silero" not in out.getvalue()


def test_report_never_includes_transcript_or_audio():
    out = io.StringIO()
    actions = [("one", lambda: "secret phrase"), ("two", lambda: b"secret audio")]
    assert probe.measure(actions, out, lambda: (1, 2)) == 0
    assert "secret" not in out.getvalue()
