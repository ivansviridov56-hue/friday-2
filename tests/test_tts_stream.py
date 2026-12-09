from __future__ import annotations

import io
import wave

import pytest

from friday.tts_stream import speak_stream


def make_wav(seconds: float, rate: int = 48000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as writer:
        writer.setnchannels(1)
        writer.setsampwidth(2)
        writer.setframerate(rate)
        writer.writeframes(b"\x00\x00" * int(seconds * rate))
    return buf.getvalue()


def test_speak_stream_synthesizes_and_plays_in_order() -> None:
    events: list[tuple] = []
    played = speak_stream(
        iter(["Привет!", "   ", "Как дела?"]),
        play=lambda audio: events.append(("play", len(audio))),
        engine=lambda chunk: make_wav(1.2),
        on_chunk=lambda text, seconds: events.append(("chunk", text, seconds)),
    )
    assert played == 2
    assert events[0][0:2] == ("chunk", "Привет!")
    assert events[0][2] == pytest.approx(1.2)
    assert events[1][0] == "play"
    assert events[2][0:2] == ("chunk", "Как дела?")
    assert events[3][0] == "play"


def test_speak_stream_skips_failed_chunk_and_continues() -> None:
    heard: list[str] = []

    def engine(chunk: str) -> bytes:
        if "сломанный" in chunk:
            raise RuntimeError("boom")
        return make_wav(0.8)

    played = speak_stream(
        iter(["Первый.", "сломанный кусок.", "Третий."]),
        play=lambda audio: None,
        engine=engine,
        on_chunk=lambda text, _: heard.append(text),
    )
    assert played == 2
    assert heard == ["Первый.", "Третий."]
