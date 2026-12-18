"""The startup probe must not need models or Windows for its orchestration tests."""
import io
import sys
from unittest.mock import Mock

import pytest

from friday import startup_memory as probe


def test_measure_signed_changes_and_keep_models_alive():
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
