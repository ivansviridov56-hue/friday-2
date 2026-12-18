"""Run python -m friday.startup_memory with the desktop assistant closed."""
from __future__ import annotations

import argparse
import ctypes as ct
import gc
import io
import logging
import os
import subprocess
import sys
import time
from collections.abc import Callable, Iterable, Iterator
from datetime import datetime
from importlib import import_module
from pathlib import Path
from typing import TextIO

ROOT = Path(__file__).resolve().parent.parent
log = logging.getLogger(__name__)
Step = tuple[str, Callable[[], object]]


class _Counters(ct.Structure):
    """PROCESS_MEMORY_COUNTERS_EX from psapi.h (native pointer width)."""

    _fields_ = [("cb", ct.c_uint32), ("faults", ct.c_uint32)] + [
        (field, ct.c_size_t) for field in (
            "peak_working", "working", "peak_paged", "paged", "peak_nonpaged",
            "nonpaged", "pagefile", "peak_pagefile", "private",
        )
    ]


def memory_with_peak() -> tuple[float, float, float]:
    """Current working set, private commit and lifetime peak working set in MiB."""
    get_info = ct.WinDLL("psapi", use_last_error=True).GetProcessMemoryInfo
    get_info.argtypes = [ct.c_void_p, ct.POINTER(_Counters), ct.c_uint32]
    get_info.restype = ct.c_int
    counters = _Counters(cb=ct.sizeof(_Counters))
    # Windows defines -1 as the current process pseudo-handle.
    if not get_info(-1, ct.byref(counters), counters.cb):
        raise ct.WinError(ct.get_last_error())
    return counters.working / 2**20, counters.private / 2**20, counters.peak_working / 2**20


def memory() -> tuple[float, float]:
    """Current process working set and private commit in MiB."""
    return memory_with_peak()[:2]


def load_config() -> str:
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")
    engine = (os.getenv("TTS_ENGINE") or "").strip().lower() or "silero"
    if engine not in ("edge", "silero"):
        raise ValueError("Unsupported voice engine")
    return engine


def gpu_memory() -> float | None:
    """Sum current process dedicated usage across Windows GPU adapters in MiB."""
    command = (
        "$ErrorActionPreference='Stop'; "
        "Get-CimInstance Win32_PerfFormattedData_GPUPerformanceCounters_GPUProcessMemory "
        "-Property Name,DedicatedUsage | Where-Object { "
        f"$_.Name -like 'pid_{os.getpid()}_*'"
        " } | ForEach-Object { $_.DedicatedUsage }"
    )
    try:
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
            capture_output=True, check=True, timeout=6,
        )
        values = result.stdout.split()
        return sum(map(int, values)) / 2**20 if values else None
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def decode(wav: bytes) -> object:
    """Use Whisper's decoder to resample one in-memory phrase for all passes."""
    from faster_whisper.audio import decode_audio
    from friday.stt import SAMPLE_RATE

    return decode_audio(io.BytesIO(wav), sampling_rate=SAMPLE_RATE)


def _settle(name: str) -> Iterator[Step]:
    yield f"{name} после сборки мусора Python", gc.collect
    yield f"{name} после 10 с покоя", lambda: time.sleep(10)


def stages(repeat: int = 0) -> Iterator[Step]:
    """Keep both models alive until the last reading. Never open a microphone."""
    yield "Импорт Пятницы", lambda: import_module("friday.voice")
    engine = load_config()
    yield "Импорт интерфейса", lambda: import_module("webview")
    if engine == "silero":
        yield "Импорт PyTorch", lambda: import_module("torch")
        yield "Импорт Silero", lambda: import_module("silero")
        from friday.tts_silero import SileroVoice, WARM_UP_TEXT

        voice = SileroVoice()
        yield "Модель Silero", voice._get_model
        yield "Синтез Silero без воспроизведения", lambda: voice.synthesize(WARM_UP_TEXT)
    else:
        yield "Edge TTS без локального синтеза", lambda: None

    from friday.cuda_dlls import add_cuda_dll_dirs
    from friday.stt import SpeechToText

    yield "Библиотеки CUDA", add_cuda_dll_dirs
    yield "Импорт faster-whisper", lambda: import_module("faster_whisper")
    speech = SpeechToText()
    yield "Модель Whisper", speech._get_model
    yield "Прогрев Whisper на тишине", speech.warm_up
    if not repeat:
        return

    if engine == "silero":
        phrase = "Сегодня хорошая погода. Расскажи, какие у меня планы на завтра."
        wav = b""

        def synthesize() -> None:
            nonlocal wav
            wav = b""
            wav = voice.synthesize(phrase)

        for i in range(repeat):
            yield f"Silero {i + 1}", synthesize
        yield from _settle("Silero")
        audio = None

        def prepare_audio() -> None:
            nonlocal audio, wav
            audio = decode(wav)
            wav = b""

        yield "Подготовка записи для Whisper", prepare_audio

        def recognize() -> str:
            return "речь" if speech.transcribe(audio) else "пусто"

        for i in range(repeat):
            yield f"Whisper {i + 1}", recognize
    else:
        for i in range(repeat):
            yield f"Whisper на тишине {i + 1}", speech.warm_up
    yield from _settle("Whisper")


def measure(steps: Iterable[Step], out: TextIO,
            read: Callable[[], tuple[float, float]] = memory,
            gpu: Callable[[], float | None] | None = None) -> int:
    """Flush every checkpoint. Do not copy exception messages or paths into reports."""
    previous = None
    label = "Python"
    try:
        for label, action in _with_baseline(steps):
            log.info("%s…", label)
            result = action()
            current = read()
            values = [f"{v:.2f}" if previous is None else f"{v:.2f} ({v-old:+.2f})"
                      for v, old in zip(current, previous or current)]
            if gpu is not None:
                dedicated = gpu()
                values.append("н/д" if dedicated is None else f"{dedicated:.2f}")
            if isinstance(result, str) and result in ("речь", "пусто"):
                label += f" ({result})"
            out.write(" | ".join([label, *values]) + "\n")
            del result
            out.flush()
            previous = current
            label = "Подготовка следующего этапа"
    except Exception as exc:
        error = f"Ошибка — {label} ({type(exc).__name__})"
        out.write(error + "\n")
        log.error("%s", error)
        return 1
    return 0


def _with_baseline(steps: Iterable[Step]) -> Iterator[Step]:
    yield "Python", lambda: None
    yield from steps


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeat", type=int, choices=range(1, 21), metavar="1..20",
                        help="Повторить голосовые операции и измерить видеопамять.")
    repeat = parser.parse_args().repeat or 0
    if sys.platform != "win32":
        log.error("Замер доступен в Windows.")
        return 1
    path = ROOT / "data" / "probes" / datetime.now().strftime("startup_%Y%m%d_%H%M%S.txt")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf-8") as out:
            log.info("Отчёт — %s", path.relative_to(ROOT))
            out.write("Последовательный запуск без окна. В скобках изменение за шаг.\n"
                      "Этап | Рабочий набор, МиБ | Частная выделенная память, МиБ")
            if repeat:
                out.write(" | Выделенная видеопамять процесса, МиБ")
            out.write("\n")
            return measure(stages(repeat), out, gpu=gpu_memory if repeat else None)
    except OSError as exc:
        log.error("Не удалось записать отчёт (%s)", type(exc).__name__)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
