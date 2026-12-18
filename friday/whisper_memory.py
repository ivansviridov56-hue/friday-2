"""Isolated Windows Whisper trials. Run python -m friday.whisper_memory."""
from __future__ import annotations

import io
import json
import logging
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter, sleep

import numpy as np

from friday.startup_memory import ROOT, decode, gpu_memory, memory_with_peak
from friday.stt import SAMPLE_RATE, SpeechToText

log = logging.getLogger(__name__)
WARM = "Проверка голосового управления."
FIRST = "Открой настройки."
PHRASES = (
    "Включи музыку.",
    "Поставь на паузу.",
    "Который сейчас час?",
    "Сделай немного тише.",
    "Какая погода будет завтра утром в городе Мозыре?",
    "Найди в интернете расписание поездов из Минска в Гомель на следующую пятницу.",
    "Уменьши громкость музыки и расскажи мне о последних новостях спорта за эту неделю.",
    "Напомни мне вечером зайти в магазин за молоком и позвонить родителям после работы.",
)
CONTROL = ("float16", "silence")
TRIALS = (CONTROL, ("float16", "none"), ("float16", "speech"),
          ("int8_float16", "silence"), ("int8_float16", "speech"), CONTROL)


def errors(reference: str, heard: str) -> tuple[int, int]:
    """Word edit distance and denominator, ignoring punctuation, case and ё/е."""
    def words(text: str) -> list[str]:
        return re.findall(r"\w+", text.lower().replace("ё", "е"))

    target, actual = words(reference), words(heard)
    row = list(range(len(actual) + 1))
    for i, word in enumerate(target, 1):
        previous, row = row, [i]
        for j, other in enumerate(actual, 1):
            row.append(min(row[-1] + 1, previous[j] + 1,
                           previous[j - 1] + (word != other)))
    return row[-1], len(target)


def _prepare(path: Path) -> dict:
    # Generate once in a separate process so Torch is absent from STT measurements.
    from friday.tts_silero import SileroVoice

    voice = SileroVoice()
    clips = [decode(voice.synthesize(text)) for text in (WARM, FIRST, *PHRASES)]
    np.savez(path, *clips)
    return {"seconds": [round(len(clip) / SAMPLE_RATE, 2) for clip in clips]}


def snapshot() -> list[float | None]:
    return [*memory_with_peak(), gpu_memory()]


def benchmark(stt: SpeechToText, clips: list, warm: str) -> dict:
    """Time complete transcriptions with VAD. Keep memory queries outside timings."""
    readings = [snapshot()]
    start = perf_counter()
    if warm == "silence":
        stt.warm_up()
    elif warm == "speech":
        stt.transcribe(clips[0])
    warm_ms = (perf_counter() - start) * 1000 if warm != "none" else 0
    readings.append(snapshot())
    start = perf_counter()
    first_text = stt.transcribe(clips[1])
    first_ms = (perf_counter() - start) * 1000
    readings.append(snapshot())
    short, long = [], []
    edits = total = exact = 0
    misses = [0] * len(PHRASES)
    for _ in range(3):
        for i, reference in enumerate(PHRASES):
            start = perf_counter()
            heard = stt.transcribe(clips[i + 2])
            elapsed = (perf_counter() - start) * 1000
            (short if i < 4 else long).append(elapsed)
            count, size = errors(reference, heard)
            edits += count
            total += size
            exact += count == 0
            misses[i] += count != 0
        readings.append(snapshot())
    sleep(10)
    readings.append(snapshot())
    return dict(warm=warm_ms, first=first_ms, first_ok=errors(FIRST, first_text)[0] == 0,
                short=median(short), long=median(long), exact=exact, wer=100 * edits / total,
                misses=misses, readings=readings)


def precision_error(requested: str, supported: set[str]) -> str | None:
    if requested not in supported:
        return "Тип вычислений недоступен на этой видеокарте"
    return None


def _trial(path: Path | io.BytesIO, precision: str, warm: str) -> dict:
    from friday.cuda_dlls import add_cuda_dll_dirs

    add_cuda_dll_dirs()
    import ctranslate2

    error = precision_error(precision, ctranslate2.get_supported_compute_types("cuda"))
    if error:
        return {"error": error, "unsupported": True}
    with np.load(path, allow_pickle=False) as data:
        clips = [data[f"arr_{i}"] for i in range(len(PHRASES) + 2)]
    stt = SpeechToText(compute_type=precision)
    model = stt._get_model().model
    if model.compute_type != precision or model.device != "cuda":
        return {"error": "Фактический режим модели отличается от запрошенного"}
    return benchmark(stt, clips, warm)


def worker(*args: str, audio: bytes | None = None) -> dict:
    """Input for microphone trials stays in memory and travels through a pipe."""
    try:
        process = subprocess.run(
            [sys.executable, "-m", "friday.whisper_memory", "--worker", *args],
            cwd=ROOT, timeout=300, capture_output=True, check=True, input=audio,
        )
        return json.loads(process.stdout.splitlines()[-1])
    except (OSError, ValueError, IndexError, subprocess.SubprocessError) as exc:
        return {"error": type(exc).__name__}


def summary(data: dict) -> str:
    if "error" in data:
        return f"Пропуск — {data['error']}"
    first = "точно" if data["first_ok"] else "расхождение"
    lines = [
        f"Прогрев {data['warm']:.1f} мс | первая команда {data['first']:.1f} мс ({first})",
        f"Медиана, мс | короткие {data['short']:.1f} | длинные {data['long']:.1f}",
        f"Точно {data['exact']}/{3 * len(PHRASES)} | WER {data['wer']:.2f}% | "
        f"Неточных по фразам {data['misses']}",
    ]
    labels = ("Модель", "Прогрев", "Первая команда", "Серия 1", "Серия 2", "Серия 3", "Покой 10 с")
    for label, values in zip(labels, data["readings"], strict=True):
        lines.append(label + " | " + " / ".join(
            "н/д" if value is None else f"{value:.2f}" for value in values))
    return "\n".join(lines)


def compare(audio: Path, report: Path) -> int:
    log.info("Подготовка тестовой речи Silero…")
    prepared = worker(str(audio))
    if "error" in prepared:
        log.error("Не удалось подготовить речь (%s)", prepared["error"])
        return 1
    failed = False
    with report.open("x", encoding="utf-8") as out:
        out.write("Whisper large-v3-turbo, CUDA. Синтетическая речь Silero.\n"
                  "МиБ — рабочий набор / частная память / пик рабочего набора "
                  "с начала процесса / выделенная видеопамять в момент замера.\n"
                  f"Длительность, с (прогрев, первая команда, фразы) {prepared['seconds']}\n")
        for i, phrase in enumerate(PHRASES, 1):
            out.write(f"{i}. {phrase}\n")
        for index, (precision, warm) in enumerate(TRIALS, 1):
            name = f"{index}/{len(TRIALS)} — {precision}, {warm}"
            log.info("%s", name)
            data = worker(str(audio), precision, warm)
            failed |= "error" in data and not data.get("unsupported", False)
            out.write(f"\n{name}\n{summary(data)}\n")
            out.flush()
            if "error" in data:
                log.warning("%s", data["error"])
    return int(failed)


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if sys.platform != "win32":
        log.error("Замер доступен в Windows.")
        return 1
    if sys.argv[1:2] == ["--worker"]:
        try:
            if len(sys.argv) == 5 and sys.argv[2] == "-":
                with io.BytesIO(sys.stdin.buffer.read()) as stream:
                    result = _trial(stream, *sys.argv[3:])
            else:
                path = Path(sys.argv[2])
                result = _prepare(path) if len(sys.argv) == 3 else _trial(path, *sys.argv[3:])
        except Exception as exc:
            result = {"error": type(exc).__name__}
        sys.stdout.write("\n" + json.dumps(result) + "\n")
        return 0
    report = ROOT / "data" / "probes" / datetime.now().strftime("whisper_%Y%m%d_%H%M%S.txt")
    try:
        report.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory() as folder:
            status = compare(Path(folder) / "speech.npz", report)
        if report.exists():
            log.info("Отчёт — %s", report.relative_to(ROOT))
        return status
    except OSError as exc:
        log.error("Ошибка замера (%s)", type(exc).__name__)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
