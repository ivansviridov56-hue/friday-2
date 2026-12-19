"""Offline checks for the isolated GigaAM comparison."""
from contextlib import nullcontext
import io
import json
from unittest.mock import Mock

import numpy as np
import pytest

from friday import gigaam_mic as probe


def test_preflight_failure_never_records(tmp_path, monkeypatch):
    record = Mock()
    monkeypatch.setattr(probe.mic, "record", record)
    monkeypatch.setattr(probe, "worker", Mock(return_value={"error": "CUDA"}))
    assert probe.compare(Mock(), tmp_path / "report") == 1
    record.assert_not_called()


def test_both_recognizers_receive_identical_takes(tmp_path, monkeypatch):
    clips = [np.full(16000, i / 10, np.float32) for i in range(10)]
    monkeypatch.setattr(probe.mic, "record", Mock(side_effect=clips))
    monkeypatch.setattr(probe.bench, "sleep", Mock())
    monkeypatch.setattr(probe.bench, "snapshot", lambda: [1, 2, 3, 4])
    fake = Mock()
    fake.transcribe.return_value = "private transcript"
    result = probe.bench.benchmark(fake, clips, "speech")
    whisper = Mock(return_value=result)
    giga = Mock(side_effect=[{"ready": True}, result])
    monkeypatch.setattr(probe.bench, "worker", whisper)
    monkeypatch.setattr(probe, "worker", giga)
    path = tmp_path / "report"
    assert probe.compare(Mock(), path) == 0
    payload = giga.call_args.args[0]
    whisper.assert_called_once_with("-", "float16", "speech", audio=payload)
    with np.load(io.BytesIO(payload)) as data:
        np.testing.assert_array_equal([data[key] for key in data.files], clips)
    report = path.read_text(encoding="utf-8")
    assert "private" not in report and "GigaAM" in report and "Whisper" in report
    assert "0/8" in report


def test_worker_uses_separate_python_and_stdin(monkeypatch):
    run = Mock(return_value=Mock(stdout=b'log\n{"ready": true}\n'))
    monkeypatch.setattr(probe.subprocess, "run", run)
    assert probe.worker(b"secret") == {"ready": True}
    assert run.call_args.args[0][0] == str(probe.PYTHON)
    assert run.call_args.kwargs["input"] == b"secret"
    assert "secret" not in repr(run.call_args.args)


@pytest.mark.parametrize("failure", [FileNotFoundError(), probe.subprocess.TimeoutExpired("x", 5)])
def test_child_failure_is_reported(monkeypatch, failure):
    monkeypatch.setattr(probe.subprocess, "run", Mock(side_effect=failure))
    assert "error" in probe.worker()


def test_silent_preflight_checks_inference_without_microphone(monkeypatch):
    recognizer = Mock()
    monkeypatch.setattr(probe, "GigaAM", lambda: recognizer)
    assert probe.trial(None)["ready"]
    audio = recognizer.transcribe.call_args.args[0]
    assert audio.dtype == np.float32 and not audio.any()


def test_error_does_not_expose_input(monkeypatch):
    monkeypatch.setattr(probe, "GigaAM", Mock(side_effect=RuntimeError("private")))
    result = json.dumps(probe.trial(None))
    assert "RuntimeError" in result and "private" not in result


def test_adapter_uses_e2e_and_waits_for_gpu():
    adapter = probe.GigaAM.__new__(probe.GigaAM)
    adapter.device = "cuda"
    adapter.torch = Mock()
    adapter.torch.inference_mode.return_value = nullcontext()
    adapter.model = Mock(return_value=("features", "sizes"))
    adapter.model.decode.return_value = {"raw": ["raw"], "e2e": ["Включи музыку."]}
    clip = np.zeros(48000, np.float32)
    assert adapter.transcribe(clip) == "Включи музыку."
    adapter.torch.from_numpy.assert_called_once_with(clip)
    adapter.torch.tensor.assert_called_once_with([48000], device="cuda")
    adapter.model.decode.assert_called_once_with("features", "sizes")
    adapter.torch.cuda.synchronize.assert_called_once()


def test_giga_trial_uses_speech_warmup_and_ordered_clips(monkeypatch):
    buffer = io.BytesIO()
    clips = [np.full(160, i, np.float32) for i in range(10)]
    np.savez(buffer, *clips)
    model = Mock()
    monkeypatch.setattr(probe, "GigaAM", lambda: model)
    measure = Mock(return_value={"exact": 24})
    monkeypatch.setattr(probe.bench, "benchmark", measure)
    assert probe.trial(buffer.getvalue()) == {"exact": 24}
    recognizer, received, warm = measure.call_args.args
    assert recognizer is model and warm == "speech"
    np.testing.assert_array_equal(received, clips)


def test_live_decode_skips_raw_head():
    adapter = probe.GigaAM.__new__(probe.GigaAM)
    adapter.live_e2e = True
    adapter.model = Mock()
    adapter.model.heads = {"e2e": "head"}
    adapter.model.decodings = {"e2e": "decoder"}
    adapter.model._decode_head.return_value = [("Включи музыку.", None)]
    assert adapter._text("features", "sizes") == "Включи музыку."
    adapter.model._decode_head.assert_called_once_with("head", "decoder", "features", "sizes")
    adapter.model.decode.assert_not_called()


def test_live_decode_uses_public_api_if_single_head_unavailable():
    adapter = probe.GigaAM.__new__(probe.GigaAM)
    adapter.live_e2e = True
    adapter.model = Mock(spec=["decode"])
    adapter.model.decode.return_value = {"e2e": ["Привет"]}
    assert adapter._text("features", "sizes") == "Привет"
