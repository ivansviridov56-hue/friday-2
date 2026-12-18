"""Offline checks for the isolated Silero benchmark."""
import os
import subprocess
from unittest.mock import Mock

import pytest

from friday import silero_memory as probe


def test_cache_change_is_local_to_worker(monkeypatch):
    monkeypatch.setenv("ONEDNN_PRIMITIVE_CACHE_CAPACITY", "256")
    assert probe.environment("normal")["ONEDNN_PRIMITIVE_CACHE_CAPACITY"] == "256"
    assert probe.environment("inference")["ONEDNN_PRIMITIVE_CACHE_CAPACITY"] == "256"
    for mode in ("cache32", "both"):
        assert probe.environment(mode)["ONEDNN_PRIMITIVE_CACHE_CAPACITY"] == "32"
    assert os.environ["ONEDNN_PRIMITIVE_CACHE_CAPACITY"] == "256"


def test_repeated_synthesis_uses_same_voice_and_releases_audio(monkeypatch):
    voice = Mock()
    voice.synthesize.return_value = b"private sound"
    monkeypatch.setattr(probe, "memory", lambda: (150, 210))
    monkeypatch.setattr(probe, "sleep", Mock())
    data = probe.benchmark(voice, "warm")
    assert voice.synthesize.call_args_list[0].args == ("warm",)
    assert voice.synthesize.call_count == 1 + 3 * len(probe.PHRASES)
    assert len(data["hashes"]) == 3 * len(probe.PHRASES)
    assert "private sound" not in str(data)
    assert data["idle"] == (150, 210)


def test_audio_comparison_reports_partial_match():
    assert probe.match(["a", "b"], ["a", "x"]) == "1/2"
    assert probe.match(None, ["a", "b"]) == "н/д"
    assert probe.match(["a", "b"], ["a"]) == "н/д"


@pytest.mark.parametrize("error", [subprocess.TimeoutExpired("secret", 1), OSError("secret")])
def test_failure_does_not_expose_worker_details(monkeypatch, error):
    monkeypatch.setattr(subprocess, "run", Mock(side_effect=error))
    assert probe.run_worker("normal") == {"error": type(error).__name__}
