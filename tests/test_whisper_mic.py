"""Interactive microphone A/B tests without hardware, model files or a network."""
import io
import sys
from unittest.mock import Mock

import numpy as np
import pytest

from friday import whisper_memory as bench
from friday import whisper_mic as mic


def audio(value=0.1):
    return np.full(bench.SAMPLE_RATE, value, dtype=np.float32)


def test_one_take_per_prompt_and_retry_only_failed_or_rejected_clip(monkeypatch):
    recorder = Mock()
    recorder.stop.side_effect = [audio(0), audio(0.1), audio(0.2), audio(0.3)]
    replies = iter(["", "", "1", "", "", "", ""])

    def answer(prompt):
        # The stream must only be active inside a bounded recording window.
        assert recorder.open.call_count == recorder.close.call_count
        return next(replies)

    monkeypatch.setattr("builtins.input", answer)
    wait = Mock()
    first = mic.record(recorder, "test one", 5, wait)
    second = mic.record(recorder, "test two", 10, wait)
    np.testing.assert_array_equal(first, audio(0.2))
    np.testing.assert_array_equal(second, audio(0.3))
    assert [call.args[0] for call in wait.call_args_list] == [5, 5, 5, 10]
    assert recorder.start.call_count == recorder.stop.call_count == 4
    assert recorder.open.call_count == recorder.close.call_count == 4


def test_cancel_before_enter_never_opens_stream(monkeypatch):
    recorder = Mock()
    monkeypatch.setattr("builtins.input", Mock(side_effect=EOFError))
    with pytest.raises(EOFError):
        mic.record(recorder, "prompt", 5, Mock())
    recorder.open.assert_not_called()
    recorder.start.assert_not_called()


def test_interrupt_closes_microphone_and_aborts(monkeypatch):
    recorder = Mock()
    monkeypatch.setattr("builtins.input", lambda prompt: "")
    with pytest.raises(KeyboardInterrupt):
        mic.record(recorder, "prompt", 5, Mock(side_effect=KeyboardInterrupt))
    recorder.stop.assert_called_once()
    recorder.close.assert_called_once()


def test_worker_uses_stdin_not_arguments_or_files(monkeypatch):
    run = Mock(return_value=Mock(stdout=b'{"ok": true}\n'))
    monkeypatch.setattr(bench.subprocess, "run", run)
    assert bench.worker("-", "float16", "silence", audio=b"secret") == {"ok": True}
    assert run.call_args.kwargs["input"] == b"secret"
    assert "secret" not in repr(run.call_args.args)


def test_worker_reads_memory_archive(monkeypatch, capsys):
    buffer = io.BytesIO()
    np.savez(buffer, audio())
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(sys, "stdin", Mock(buffer=io.BytesIO(buffer.getvalue())))
    monkeypatch.setattr(sys, "argv", ["probe", "--worker", "-", "float16", "silence"])

    def trial(source, precision, warm):
        with np.load(source, allow_pickle=False) as data:
            np.testing.assert_array_equal(data["arr_0"], audio())
        assert (precision, warm) == bench.CONTROL
        return {"ok": True}

    monkeypatch.setattr(bench, "_trial", trial)
    assert bench.main() == 0
    assert '"ok": true' in capsys.readouterr().out


def test_same_audio_for_both_modes_no_transcript_in_report(tmp_path, monkeypatch):
    clips = [audio((i + 1) / 20) for i in range(len(bench.PHRASES) + 2)]
    recorder = Mock()
    takes = Mock(side_effect=clips)
    monkeypatch.setattr(mic, "record", takes)
    monkeypatch.setattr(bench, "snapshot", lambda: [100, 300, 150, 500])
    monkeypatch.setattr(bench, "sleep", Mock())
    calls = []

    def worker(source, precision, warm, *, audio):
        assert source == "-"
        with np.load(io.BytesIO(audio), allow_pickle=False) as data:
            received = [data[key] for key in data.files]
        np.testing.assert_array_equal(received, clips)
        calls.append((precision, warm, audio))
        model = Mock()
        model.transcribe.return_value = "private transcript"
        result = bench.benchmark(model, received, warm)
        result["unrelated"] = "private extra"
        return result

    monkeypatch.setattr(bench, "worker", worker)
    report = tmp_path / "report.txt"
    assert mic.compare(recorder, report) == 0
    assert [call.args[1] for call in takes.call_args_list] == [
        bench.WARM, bench.FIRST, *bench.PHRASES
    ]
    assert [c[:2] for c in calls] == [bench.CONTROL, ("int8_float16", "speech")]
    assert calls[0][2] == calls[1][2]
    text = report.read_text(encoding="utf-8")
    assert text.count("Точно 0/24") == 2 and "private" not in text
    assert list(tmp_path.iterdir()) == [report]


def test_no_false_success_for_unsupported_candidate(tmp_path, monkeypatch):
    monkeypatch.setattr(mic, "record", lambda *args: audio())
    monkeypatch.setattr(bench, "worker", Mock(side_effect=[
        {"error": "TimeoutExpired"}, {"error": "unsupported", "unsupported": True},
    ]))
    report = tmp_path / "report.txt"
    assert mic.compare(Mock(), report) == 1
    text = report.read_text(encoding="utf-8")
    assert "TimeoutExpired" in text and "unsupported" in text


def test_paired_summary_flags_new_mistakes_even_with_equal_total():
    current = {"misses": [0, 3, 0, 0, 0, 0, 0, 0], "first_ok": True}
    candidate = {"misses": [0, 0, 0, 0, 3, 0, 0, 0], "first_ok": False}
    text = mic.changes(current, candidate)
    assert "Чаще ошибался на заданиях — 5" in text
    assert "Реже ошибался на заданиях — 2" in text
    assert "Первая команда — хуже" in text


def test_repeated_takes_count_as_one_command_in_summary():
    current = {"misses": [0, 0, 0, 0, 3, 0, 0, 0], "first_ok": True}
    text = mic.changes(current, current)
    assert "7/8 → 7/8" in text
    assert "Первая команда — без изменений" in text
