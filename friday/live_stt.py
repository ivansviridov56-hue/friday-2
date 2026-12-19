"""Live speech recognition. Call from the assistant's serialized STT path."""
from __future__ import annotations

import io
import json
import logging
import struct
import subprocess
import sys
import threading
import time
import wave
from collections.abc import Callable
from contextlib import redirect_stdout
from pathlib import Path
from typing import Protocol

import numpy as np

from friday.stt import SAMPLE_RATE, SpeechToText

log = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parents[1]
PYTHON = ROOT / "data" / "gigaam-env" / "Scripts" / "python.exe"
COMMAND = [str(PYTHON), "-E", "-m", "friday.live_stt"]
START_TIMEOUT = 90
HEADER = struct.Struct("<I")


def installed() -> bool:
    cache = Path.home() / ".cache" / "gigaam"
    return PYTHON.is_file() and all(
        (cache / ("v4_rnnt" + suffix)).is_file()
        for suffix in (".ckpt", "_raw_tokenizer.model", "_e2e_tokenizer.model")
    )


class Decoder(Protocol):
    def transcribe(self, audio: np.ndarray) -> str: ...


def serve(model: Decoder) -> None:
    """One length-prefixed float32 request, one ASCII JSON line per reply."""
    source, sink = sys.stdin.buffer, sys.stdout.buffer
    with redirect_stdout(sys.stderr):
        model.transcribe(np.zeros(3 * SAMPLE_RATE, dtype=np.float32))
        sink.write(b'{"ready":true}\n')
        sink.flush()
        previous = time.perf_counter()
        while header := source.read(HEADER.size):
            size, = HEADER.unpack(header)
            raw = source.read(size)
            if len(raw) != size:
                return
            audio = np.frombuffer(raw, np.float32).copy()
            start = time.perf_counter()
            text = model.transcribe(audio)
            end = time.perf_counter()
            reply = {"text": text, "model_ms": (end - start) * 1000,
                     "idle_ms": (start - previous) * 1000}
            previous = end
            sink.write(json.dumps(reply).encode("ascii") + b"\n")
            sink.flush()


class GigaWorker:
    """Keep Torch CUDA in its own Python process, with no audio files."""

    def __init__(self, stop: threading.Event) -> None:
        self.stop = stop
        self.process = subprocess.Popen(
            COMMAND, cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )

    def _exchange(self, payload: bytes, timeout: float) -> dict:
        # Windows anonymous pipes do not support select. Bound writes as well as reads.
        proc = self.process
        done = threading.Event()
        reply = []

        def transfer() -> None:
            try:
                if payload:
                    proc.stdin.write(HEADER.pack(len(payload)))
                    proc.stdin.write(payload)
                    proc.stdin.flush()
                reply.append(proc.stdout.readline(1024 * 1024))
            except (OSError, ValueError):
                pass
            finally:
                done.set()

        threading.Thread(target=transfer, daemon=True, name="gigaam-pipe").start()
        deadline = time.monotonic() + timeout
        while not done.wait(0.1):
            if self.stop.is_set() or time.monotonic() >= deadline:
                raise TimeoutError("GigaAM interrupted")
        if not reply or not reply[0]:
            raise RuntimeError("GigaAM worker exited")
        return json.loads(reply[0])

    def warm_up(self) -> None:
        if self._exchange(b"", START_TIMEOUT).get("ready") is not True:
            raise RuntimeError("GigaAM failed to start")

    def transcribe(self, audio: np.ndarray) -> str:
        start = time.perf_counter()
        reply = self._exchange(np.asarray(audio, dtype=np.float32).tobytes(), 10)
        total_ms = (time.perf_counter() - start) * 1000
        text = reply["text"]
        log.info("GigaAM model_ms=%.1f overhead_ms=%.1f idle_ms=%.0f",
                 reply["model_ms"], max(0, total_ms - reply["model_ms"]), reply["idle_ms"])
        if not isinstance(text, str):
            raise ValueError("Invalid GigaAM response")
        return text.strip()

    def close(self) -> None:
        proc = self.process
        if proc.poll() is None:
            proc.kill()
        proc.wait(timeout=3)
        proc.stdin.close()
        proc.stdout.close()


def _speech_clip(engine: Callable[[str], bytes]) -> np.ndarray:
    """Convert local Silero PCM to 16 kHz for a private, inaudible warm-up."""
    wav = engine("Проверка голосового управления.")
    with wave.open(io.BytesIO(wav), "rb") as source:
        rate = source.getframerate()
        if (source.getnchannels(), source.getsampwidth()) != (1, 2) or rate not in (16000, 48000):
            raise ValueError("Unexpected Silero WAV format")
        samples = np.frombuffer(source.readframes(source.getnframes()), "<i2")
    stride = rate // SAMPLE_RATE
    count = samples.size // stride
    if not count:
        raise ValueError("Empty warm-up")
    blocks = samples[:count * stride].reshape(count, stride)
    return blocks.mean(axis=1, dtype=np.float32) / np.float32(32768)


class LiveSTT:
    """Use the cached model when available. Fail over once per session."""

    def __init__(self, engine: str | None, stop: threading.Event) -> None:
        self.engine = (engine or "auto").strip().lower()
        self.stop = stop
        self.giga: GigaWorker | None = None
        self.whisper: SpeechToText | None = None

    def _fallback(self, exc: Exception) -> None:
        log.warning("GigaAM unavailable (%s)", type(exc).__name__)
        self.close()
        if not self.stop.is_set():
            self._start_whisper()

    def _start_whisper(self) -> None:
        self.whisper = SpeechToText()
        self.whisper.warm_up()
        log.info("STT ready: Whisper")

    def warm_up(self, engine: Callable[[str], bytes] | None = None) -> None:
        if self.engine == "gigaam" or (self.engine == "auto" and installed()):
            try:
                self.giga = GigaWorker(self.stop)
                self.giga.warm_up()
                if engine is not None and not self.stop.is_set():
                    try:
                        clip = _speech_clip(engine)
                    except Exception as exc:
                        log.warning("STT speech warm-up skipped (%s)", type(exc).__name__)
                    else:
                        if not self.stop.is_set():
                            started = time.monotonic()
                            heard = self.giga.transcribe(clip)
                            log.info("GigaAM speech warm-up: %.0f ms, nonempty=%s",
                                     (time.monotonic() - started) * 1000, bool(heard))
                if self.stop.is_set():
                    return
                log.info("STT ready: GigaAM v4 RNNT")
            except Exception as exc:
                self._fallback(exc)
        else:
            self._start_whisper()

    def transcribe(self, audio: np.ndarray) -> str:
        if not audio.size or self.stop.is_set():
            return ""
        if self.giga is not None:
            try:
                return self.giga.transcribe(audio)
            except Exception as exc:
                self._fallback(exc)
        if self.stop.is_set() or self.whisper is None:
            return ""
        return self.whisper.transcribe(audio)

    def close(self) -> None:
        worker, self.giga = self.giga, None
        if worker is not None:
            worker.close()


if __name__ == "__main__":
    with redirect_stdout(sys.stderr):
        from friday.gigaam_mic import GigaAM
        decoder = GigaAM(live_e2e=True)
    serve(decoder)
