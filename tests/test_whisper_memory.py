"""Model-free checks for the Whisper benchmark."""
import subprocess
from unittest.mock import Mock

import pytest

from friday import whisper_memory as probe


@pytest.mark.parametrize("reference,heard,errors", [
    ("Включи ещё!", "включи ЕЩЕ", 0),
    ("включи музыку", "выключи музыку", 1),
    ("открой браузер", "открой", 1),
    ("открой", "открой мой браузер", 2),
    ("поставь на паузу", "", 3),
])
def test_word_errors(reference, heard, errors):
    assert probe.errors(reference, heard) == (errors, len(reference.split()))


@pytest.mark.parametrize("warm", ["silence", "speech", "none"])
def test_warmup_and_first_call_excluded_from_steady_timings(warm, monkeypatch):
    stt = Mock()
    stt.transcribe.side_effect = lambda clip: clip
    clips = ["прогрев", "первый запрос", *probe.PHRASES]
    clock = iter(range(500))
    monkeypatch.setattr(probe, "perf_counter", lambda: next(clock))
    monkeypatch.setattr(probe, "snapshot", lambda: [100, 300, 150, None])
    monkeypatch.setattr(probe, "sleep", Mock())
    data = probe.benchmark(stt, clips, warm)
    assert stt.warm_up.call_count == int(warm == "silence")
    spoken = [call.args[0] for call in stt.transcribe.call_args_list]
    assert spoken == (clips[:1] if warm == "speech" else []) + clips[1:2] + clips[2:] * 3
    assert data["first"] == 1000 and data["short"] == data["long"] == 1000
    assert data["wer"] == 0
    assert data["exact"] == 3 * len(probe.PHRASES)
    assert "н/д" in probe.summary(data)
    assert "первый запрос" not in str(data)


def test_failed_worker_preserves_privacy_and_allows_next_trial(monkeypatch):
    run = Mock(side_effect=[subprocess.TimeoutExpired("secret", 1),
                            Mock(stdout=b'log\n{"ok": true}\n')])
    monkeypatch.setattr(subprocess, "run", run)
    assert probe.worker("a") == {"error": "TimeoutExpired"}
    assert probe.worker("b") == {"ok": True}


def test_unsupported_precision_is_not_silently_substituted():
    assert probe.precision_error("int8_float16", {"float16"}) is not None
    assert probe.precision_error("float16", {"float16"}) is None


def test_compare_reuses_synthetic_inputs_and_continues_after_failure(tmp_path, monkeypatch):
    import sys
    from types import SimpleNamespace

    import numpy as np

    from friday import cuda_dlls, tts_silero

    monkeypatch.setattr(cuda_dlls, "add_cuda_dll_dirs", Mock())
    monkeypatch.setitem(sys.modules, "ctranslate2", SimpleNamespace(
        get_supported_compute_types=lambda device: {"float16", "int8_float16"},
    ))
    voice = Mock()
    monkeypatch.setattr(tts_silero, "SileroVoice", lambda: voice)
    monkeypatch.setattr(probe, "decode", lambda wav: np.ones(16000, dtype=np.float32))
    monkeypatch.setattr(probe, "snapshot", lambda: [100, 300, 150, 200])
    monkeypatch.setattr(probe, "sleep", Mock())

    def load(compute_type):
        stt = Mock()
        model = stt._get_model.return_value.model
        model.compute_type, model.device = compute_type, "cuda"
        stt.transcribe.return_value = "private transcript"
        return stt

    monkeypatch.setattr(probe, "SpeechToText", load)
    calls = []

    def run(path, *args):
        if not args:
            return probe._prepare(path)
        calls.append(args)
        if len(calls) == 2:
            return {"error": "TimeoutExpired"}
        return probe._trial(path, *args)

    monkeypatch.setattr(probe, "worker", run)
    report = tmp_path / "report.txt"
    assert probe.compare(tmp_path / "clips.npz", report) == 1
    text = report.read_text(encoding="utf-8")
    assert tuple(calls) == probe.TRIALS
    assert calls[0] == calls[-1] == ("float16", "silence")
    assert voice.synthesize.call_count == len(probe.PHRASES) + 2
    assert "private transcript" not in text and "TimeoutExpired" in text
    assert text.count("Точно 0/24") == len(calls) - 1
