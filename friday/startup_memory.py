"""Run python -m friday.startup_memory with the desktop assistant closed."""
from __future__ import annotations

import ctypes as ct
import logging
import os
import sys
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


def memory() -> tuple[float, float]:
    """Current process working set and private commit in MiB."""
    get_info = ct.WinDLL("psapi", use_last_error=True).GetProcessMemoryInfo
    get_info.argtypes = [ct.c_void_p, ct.POINTER(_Counters), ct.c_uint32]
    get_info.restype = ct.c_int
    counters = _Counters(cb=ct.sizeof(_Counters))
    # Windows defines -1 as the current process pseudo-handle.
    if not get_info(-1, ct.byref(counters), counters.cb):
        raise ct.WinError(ct.get_last_error())
    return counters.working / 2**20, counters.private / 2**20


def load_config() -> str:
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")
    engine = (os.getenv("TTS_ENGINE") or "").strip().lower() or "silero"
    if engine not in ("edge", "silero"):
        raise ValueError("Unsupported voice engine")
    return engine


def stages() -> Iterator[Step]:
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


def measure(steps: Iterable[Step], out: TextIO,
            read: Callable[[], tuple[float, float]] = memory) -> int:
    """Flush every checkpoint. Do not copy exception messages or paths into reports."""
    previous = None
    label = "Python"
    try:
        for label, action in _with_baseline(steps):
            log.info("%s…", label)
            action()
            current = read()
            values = [f"{v:.2f}" if previous is None else f"{v:.2f} ({v-old:+.2f})"
                      for v, old in zip(current, previous or current)]
            out.write(f"{label} | {values[0]} | {values[1]}\n")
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
    if sys.platform != "win32":
        log.error("Замер доступен в Windows.")
        return 1
    path = ROOT / "data" / "probes" / datetime.now().strftime("startup_%Y%m%d_%H%M%S.txt")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf-8") as out:
            log.info("Отчёт — %s", path.relative_to(ROOT))
            out.write("Последовательный запуск без окна. В скобках изменение за шаг.\n"
                      "Этап | Рабочий набор, МиБ | Частная выделенная память, МиБ\n")
            return measure(stages(), out)
    except OSError as exc:
        log.error("Не удалось записать отчёт (%s)", type(exc).__name__)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
