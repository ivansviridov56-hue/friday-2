"""Blind listening test for the current and candidate Russian Silero models."""
from __future__ import annotations

import hashlib
import io
import json
import logging
import random
import re
import subprocess
import sys
import wave
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter, sleep
from typing import TextIO

from friday.startup_memory import ROOT, memory
from friday.tts_silero import (
    CPU_THREADS, DEFAULT_SAMPLE_RATE, DEFAULT_SPEAKER, MODEL_ID, WARM_UP_TEXT, SileroVoice, _load_model,
)

log = logging.getLogger(__name__)
MODELS = (MODEL_ID, "v5_6_ru")
# Pin the official test package. Never replace the installed Silero cache.
CANDIDATE_SHA = "04cc9b1d08ce38bcaa9d02c488d80d3e6806d17f7eaa7c95982f36a3cbf50b2e"
CANDIDATE_URL = "https://models.silero.ai/models/tts/ru/v5_6_ru.pt"
TEXTS = (
    "Добрый вечер. Я на связи.",
    "Хочешь, я включу твою любимую музыку?",
    "Отлично! Всё получилось!",
    "Сейчас 18:45. До встречи осталось 15 минут.",
    "В Мозыре сегодня будет тепло, но к вечеру возможен дождь.",
    "Открыть браузер или продолжим работать в редакторе?",
    "Я нашла обновление для Python 3.11.",
    "Ты успел! А я уже начала волноваться.",
)


def render(voice: SileroVoice, folder: Path) -> dict:
    """Save one take per phrase and time three identical passes after warm-up."""
    try:
        voice.synthesize(WARM_UP_TEXT)
    except Exception as exc:
        raise _Stage("прогрев") from exc
    times = [[] for _ in TEXTS]
    seconds = 0.0
    for run in range(3):
        for index, text in enumerate(TEXTS):
            start = perf_counter()
            try:
                wav = voice.synthesize(text)
            except Exception as exc:
                raise _Stage(f"фраза {index + 1}, проход {run + 1}") from exc
            times[index].append((perf_counter() - start) * 1000)
            if run == 0:
                with wave.open(io.BytesIO(wav), "rb") as audio:
                    if (audio.getframerate() != DEFAULT_SAMPLE_RATE or audio.getnchannels() != 1
                            or audio.getsampwidth() != 2 or not audio.getnframes()):
                        raise ValueError("Unexpected audio format")
                    seconds += audio.getnframes() / DEFAULT_SAMPLE_RATE
                (folder / f"{index + 1}.wav").write_bytes(wav)
    return dict(times=[median(row) for row in times], seconds=seconds, ram=memory()[0])


def worker(model: str, folder: Path) -> dict:
    try:
        proc = subprocess.run(
            [sys.executable, "-X", "utf8", "-m", "friday.silero_listen", "--render", model, str(folder)],
            cwd=ROOT, capture_output=True, check=True, timeout=420,
        )
        return json.loads(proc.stdout.splitlines()[-1])
    except (OSError, subprocess.SubprocessError, IndexError, ValueError) as exc:
        return {"error": type(exc).__name__}


def listen(folder: Path, report: TextIO, play: Callable[[Path], None]) -> None:
    """Balance which model plays first and hide the mapping until the final vote."""
    order = [i % 2 for i in range(len(TEXTS))]
    random.shuffle(order)
    votes = [0, 0, 0]
    for i, (text, first) in enumerate(zip(TEXTS, order, strict=True), 1):
        pair = (first, 1 - first)
        log.info("\n%d/%d. %s", i, len(TEXTS), text)
        while True:
            for number, model in enumerate(pair, 1):
                log.info("Вариант %d", number)
                play(folder / MODELS[model] / f"{i}.wav")
                if number == 1:
                    sleep(0.55)
            choice = input("Что звучит лучше? 1 / 2 / 0 — равно. Enter без цифры — повтор. ").strip()
            while choice not in ("", "0", "1", "2"):
                choice = input("Введи 1, 2, 0 или нажми Enter для повтора. ").strip()
            if choice:
                break
        winner = pair[int(choice) - 1] if choice != "0" else 2
        votes[winner] += 1
        report.write(f"{i}. {text} | {(MODELS + ('Равно',))[winner]}\n")
        report.flush()
    result = " | ".join(f"{name} — {n}" for name, n in zip((*MODELS, "Равно"), votes))
    log.info("\n%s", result)
    report.write(f"\n{result}\n")


def compare(folder: Path, report: TextIO, play: Callable[[Path], None]) -> int:
    report.write(f"Silero, {DEFAULT_SPEAKER}, {DEFAULT_SAMPLE_RATE} Гц, CPU. "
                 "Три прохода после прогрева. Время включает подготовку текста и WAV.\n")
    for model in MODELS:
        log.info("Подготовка %s…", model)
        target = folder / model
        target.mkdir()
        data = worker(model, target)
        if "runtime" in data:
            report.write(f"{model} | {data['runtime']}\n")
        if "error" in data:
            message = f"{model} — {data.get('stage', 'запуск процесса')} — {data['error']}"
            if data.get("detail"):
                message += f"\n{data['detail']}"
            log.error("%s", message)
            report.write(message + "\n")
            return 1
        times = data["times"]
        report.write(f"{model} | рабочий набор после синтеза {data['ram']:.1f} МиБ | "
                     f"длина образцов {data['seconds']:.2f} с | "
                     f"сумма медиан {sum(times):.1f} мс\n"
                     f"Медианы по фразам, мс — {[round(t, 1) for t in times]}\n")
        report.flush()
    log.info("Порядок голосов меняется. Оцени интонацию, ударения и естественность.")
    input("Проверь громкость и нажми Enter для прослушивания. ")
    listen(folder, report, play)
    return 0


class _Stage(RuntimeError):
    """Location of a synthesis failure, with the original exception chained."""


def _verified(path: Path) -> bool:
    if not path.is_file():
        return False
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() == CANDIDATE_SHA


def candidate_file(installed: Path, cache: Path, download: Callable) -> Path:
    """Reuse a verified package or obtain an independent copy atomically."""
    target = cache / "v5_6_ru.pt"
    for path in (installed, target):
        if _verified(path):
            return path
    cache.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=cache) as temp:
        path = Path(temp) / target.name
        download(CANDIDATE_URL, path, hash_prefix=CANDIDATE_SHA, progress=False)
        if not _verified(path):
            raise ValueError("SHA-256 mismatch for v5_6_ru.pt")
        path.replace(target)
    return target


def failure(stage: str, exc: Exception) -> dict:
    """Describe the underlying failure without copying a traceback or local paths."""
    if isinstance(exc, _Stage):
        stage = str(exc)
    cause = exc
    while cause.__cause__ is not None:
        cause = cause.__cause__
    lines = [line.strip() for line in str(cause).splitlines() if line.strip()]
    message = " ".join(dict.fromkeys(lines[:1] + lines[-1:]))
    message = re.sub(r"(?i)https?://\S+|(?:[a-z]:[\\/]|/|\\\\).*", "<path>", message)
    message = re.sub(r"(?i)\b(?:github_pat_|ghp_|sk-|bearer\s+|token[=: ]+)\S+", "***", message)
    frame = cause.__traceback__
    if frame:
        while frame.tb_next:
            frame = frame.tb_next
        message = f"{frame.tb_frame.f_code.co_name}, L{frame.tb_lineno} — {message}"
    return dict(error=type(cause).__name__, stage=stage, detail=message[:480])


def _render_worker(model: str, folder: Path) -> dict:
    stage = "импорт библиотек"
    runtime = f"Python {sys.version.split()[0]}"
    try:
        import silero
        import torch

        runtime += f" | PyTorch {torch.__version__}"
        if model == MODEL_ID:
            stage = "загрузка текущей модели"
            loaded = _load_model(model)
        else:
            stage = "проверка или скачивание модели"
            installed = Path(silero.__file__).parent / "model" / "v5_6_ru.pt"
            path = candidate_file(installed, ROOT / "data" / "probes" / "silero_cache",
                                  torch.hub.download_url_to_file)
            origin = "пакет Silero" if path == installed else "отдельная копия"
            runtime += f" | SHA-256 OK ({origin})"
            stage = "открытие архива PyTorch"
            # Pass a binary stream to avoid native path handling on Windows.
            with path.open("rb") as stream:
                importer = torch.package.PackageImporter(stream)
                stage = "чтение модели из архива"
                loaded = importer.load_pickle("tts_models", "model")
            stage = "подготовка CPU"
            loaded.to(torch.device("cpu"))
            torch.set_num_threads(CPU_THREADS)
        stage = "создание WAV и замер памяти"
        data = render(SileroVoice(loader=lambda: loaded), folder)
    except Exception as exc:
        data = failure(stage, exc)
    return dict(data, runtime=runtime)


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if sys.platform != "win32":
        log.error("Прослушивание доступно в Windows.")
        return 1
    if len(sys.argv) == 4 and sys.argv[1] == "--render" and sys.argv[2] in MODELS:
        data = _render_worker(sys.argv[2], Path(sys.argv[3]).resolve())
        sys.stdout.write("\n" + json.dumps(data) + "\n")
        return 0

    import winsound

    def play(path: Path) -> None:
        winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_NODEFAULT)

    path = ROOT / "data" / "probes" / datetime.now().strftime("silero_listen_%Y%m%d_%H%M%S.txt")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory() as folder, path.open("x", encoding="utf-8") as report:
            status = compare(Path(folder), report, play)
        log.info("Отчёт — %s", path.relative_to(ROOT))
        return status
    except (KeyboardInterrupt, EOFError):
        log.info("Прослушивание остановлено.")
    except (OSError, RuntimeError) as exc:
        log.error("Ошибка при прослушивании (%s)", type(exc).__name__)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
