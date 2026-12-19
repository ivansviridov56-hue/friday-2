"""Blind listening and model isolation, without speaker hardware or downloads."""
import io
from unittest.mock import Mock

import pytest

from friday import silero_listen as probe
from friday.tts_silero import MODEL_ID, samples_to_wav


def test_render_uses_fixed_text_and_checks_wave_format(tmp_path, monkeypatch):
    voice = Mock()
    wav = samples_to_wav([0.1] * 4800, 48000)
    voice.synthesize.return_value = wav
    monkeypatch.setattr(probe, "memory", lambda: (700, 1700))
    data = probe.render(voice, tmp_path)
    assert voice.synthesize.call_args_list[0].args == (probe.WARM_UP_TEXT,)
    assert [c.args[0] for c in voice.synthesize.call_args_list[1:]] == list(probe.TEXTS) * 3
    assert len(data["times"]) == len(probe.TEXTS)
    assert data["seconds"] == pytest.approx(len(probe.TEXTS) * 0.1)
    assert (tmp_path / "1.wav").read_bytes() == wav
    assert len(list(tmp_path.glob("*.wav"))) == len(probe.TEXTS)
    assert data["ram"] == 700


@pytest.mark.parametrize("wav", [samples_to_wav([1], 24000), samples_to_wav([], 48000)])
def test_invalid_sample_stops_comparison(wav, tmp_path):
    voice = Mock()
    voice.synthesize.return_value = wav
    with pytest.raises(ValueError):
        probe.render(voice, tmp_path)


def test_blind_order_replay_tie_and_scoring(monkeypatch, tmp_path, caplog):
    monkeypatch.setattr(probe, "TEXTS", ("Фраза.", "Вопрос?", "Ответ!", "Число."))
    answers = iter(["", "9", "1", "2", "0", "1"])
    monkeypatch.setattr("builtins.input", lambda prompt: next(answers))
    monkeypatch.setattr(probe, "sleep", Mock())
    monkeypatch.setattr(probe.random, "shuffle", lambda values: None)
    plays = []
    report = io.StringIO()
    with caplog.at_level("INFO"):
        probe.listen(tmp_path, report, plays.append)
    assert len(plays) == 10
    assert plays[:2] == plays[2:4]
    assert all(p.name == "1.wav" for p in plays[:4])
    assert [p.parent.name for p in plays[4:]].count(MODEL_ID) == 3
    winners = [plays[i].parent.name for i in (0, 5, 8)]
    for model in probe.MODELS:
        assert all(model not in msg for msg in caplog.messages[:-1])
        assert f"{model} — {winners.count(model)}" in report.getvalue()
    assert "Равно — 1" in report.getvalue()


def test_worker_failure_keeps_error_type_without_private_message(monkeypatch, tmp_path):
    monkeypatch.setattr(probe.subprocess, "run", Mock(side_effect=OSError("secret")))
    assert probe.worker(MODEL_ID, tmp_path) == {"error": "OSError"}


def test_candidate_is_opt_in_and_keeps_cpu_settings(monkeypatch):
    import sys
    from types import SimpleNamespace

    factory = Mock(return_value=(Mock(), "example"))
    torch = Mock()
    monkeypatch.setitem(sys.modules, "torch", torch)
    monkeypatch.setitem(sys.modules, "silero", SimpleNamespace(silero_tts=factory))
    probe._load_model()
    probe._load_model(probe.MODELS[1])
    assert [c.kwargs["speaker"] for c in factory.call_args_list] == ["v5_ru", "v5_6_ru"]
    assert torch.set_num_threads.call_count == 2
    assert torch.device.call_args.args == ("cpu",)


def test_failed_candidate_never_plays_a_fake_comparison(tmp_path, monkeypatch):
    run = Mock(side_effect=[{"times": [1.0], "seconds": 2.0, "ram": 700.0},
                            {"error": "ConnectionError"}])
    monkeypatch.setattr(probe, "worker", run)
    play = Mock()
    report = io.StringIO()
    assert probe.compare(tmp_path, report, play) == 1
    play.assert_not_called()
    assert "ConnectionError" in report.getvalue()


def test_good_candidate_cache_does_not_download(tmp_path, monkeypatch):
    import hashlib

    package = tmp_path / "v5_6_ru.pt"
    package.write_bytes(b"valid")
    monkeypatch.setattr(probe, "CANDIDATE_SHA", hashlib.sha256(b"valid").hexdigest())
    download = Mock()
    assert probe.candidate_file(package, tmp_path / "cache", download) == package
    download.assert_not_called()


def test_incomplete_cache_gets_separate_verified_copy(tmp_path, monkeypatch):
    import hashlib

    package = tmp_path / "v5_6_ru.pt"
    package.write_bytes(b"partial")
    monkeypatch.setattr(probe, "CANDIDATE_SHA", hashlib.sha256(b"valid").hexdigest())

    def download(url, path, **kwargs):
        assert url.endswith("/v5_6_ru.pt")
        assert kwargs["hash_prefix"] == probe.CANDIDATE_SHA
        path.write_bytes(b"valid")

    cached = probe.candidate_file(package, tmp_path / "cache", download)
    assert cached.read_bytes() == b"valid"
    assert package.read_bytes() == b"partial"
    assert probe.candidate_file(package, tmp_path / "cache", None) == cached


def test_bad_download_never_reaches_loader(tmp_path):
    with pytest.raises(ValueError):
        probe.candidate_file(tmp_path / "missing", tmp_path / "cache",
                             lambda url, path, **kwargs: path.write_bytes(b"truncated"))


def test_error_has_stage_and_original_cause_without_local_path(tmp_path):
    try:
        try:
            raise RuntimeError(f"PyTorchStreamReader failed reading zip archive: {tmp_path}")
        except RuntimeError as err:
            raise ValueError("wrapper") from err
    except ValueError as exc:
        data = probe.failure("прогрев", exc)
    assert data["stage"] == "прогрев"
    assert data["error"] == "RuntimeError"
    assert "PyTorchStreamReader" in data["detail"]
    assert str(tmp_path) not in data["detail"]


def test_failed_phrase_has_index_and_pass(tmp_path):
    voice = Mock()
    voice.synthesize.side_effect = [b"warm", samples_to_wav([1], 48000), RuntimeError("fail")]
    with pytest.raises(RuntimeError, match="фраза 2, проход 1"):
        probe.render(voice, tmp_path)


def test_report_includes_runtime_and_failure_context(tmp_path, monkeypatch):
    result = dict(runtime="PyTorch test", error="RuntimeError",
                  stage="прогрев", detail="unsupported operation")
    monkeypatch.setattr(probe, "worker", Mock(return_value=result))
    report = io.StringIO()
    assert probe.compare(tmp_path, report, Mock()) == 1
    for value in result.values():
        assert value in report.getvalue()
