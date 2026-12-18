"""Compare two Whisper configurations on the same local microphone recordings.

Close Friday, then run python -m friday.whisper_mic on Windows. The microphone
is opened only for each timed take. No audio files or transcripts are saved.
"""
from __future__ import annotations

import io
import logging
import sys
import time
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

import numpy as np

from friday import whisper_memory as bench
from friday.mic_level_probe import DEAD_LEVEL, frame_levels
from friday.recorder import Recorder
from friday.wake_probe import record_clip

log = logging.getLogger(__name__)
MODES = (bench.CONTROL, ("int8_float16", "speech"))


def record(recorder: Recorder, phrase: str, seconds: int,
           wait: Callable[[float], object] = time.sleep) -> np.ndarray:
    """Keep only an accepted take. Always release the device before another prompt."""
    while True:
        input(f"«{phrase}»\nНажми Enter для записи на {seconds} с. ")
        try:
            recorder.open()
            log.info("Говори сейчас. «%s»", phrase)
            clip = record_clip(recorder, seconds, sleep=wait)
        finally:
            recorder.close()
        levels = frame_levels(clip)
        if (clip.size < bench.SAMPLE_RATE // 2 or not np.isfinite(clip).all()
                or np.count_nonzero(levels > DEAD_LEVEL) < 5):
            log.warning("Слишком мало звука. Проверь микрофон и повтори фразу.")
            continue
        if input("Запись окончена. Enter — принять, 1 и Enter — повторить. ").strip() != "1":
            return clip


def changes(current: dict, candidate: dict) -> str:
    """Compare exact-match frequency per source clip, not just overall WER."""
    before, after = current["misses"], candidate["misses"]
    more, fewer = [], []
    for i, (old, new) in enumerate(zip(before, after, strict=True), 1):
        if new > old:
            more.append(str(i))
        elif new < old:
            fewer.append(str(i))
    first = "без изменений"
    if current["first_ok"] != candidate["first_ok"]:
        first = "лучше" if candidate["first_ok"] else "хуже"
    return (
        f"Без ошибок во всех повторах — {before.count(0)}/{len(before)} → "
        f"{after.count(0)}/{len(after)}\n"
        f"Первая команда — {first}\n"
        f"Чаще ошибался на заданиях — {', '.join(more) or 'нет'}\n"
        f"Реже ошибался на заданиях — {', '.join(fewer) or 'нет'}"
    )


def compare(recorder: Recorder, report: Path) -> int:
    """Record once, then use an identical in-memory archive in both workers."""
    phrases = (bench.WARM, bench.FIRST, *bench.PHRASES)
    log.info("Прочитай фразы как написано, без обращения к Пятнице. "
             "Дождись подсказки «Говори сейчас». Для отмены нажми Ctrl+C.")
    log.info("Записи остаются в памяти. В отчёт попадут только задания и показатели.")
    clips = []
    for i, phrase in enumerate(phrases, 1):
        log.info("\n%d/%d", i, len(phrases))
        clips.append(record(recorder, phrase, 5 if i <= 6 else 10))
    log.info("Микрофон закрыт. Идёт сравнение, больше говорить не нужно.")
    with io.BytesIO() as buffer:
        np.savez(buffer, *clips)
        payload = buffer.getvalue()
    del clips

    results = []
    with report.open("x", encoding="utf-8") as out:
        out.write("Whisper large-v3-turbo, CUDA. Микрофон. Два режима на одних записях.\n"
                  f"Фраза прогрева для speech — {bench.WARM}\n"
                  f"Первая команда отдельно — {bench.FIRST}\n"
                  "Точность и WER — 3 повтора 8 записей. Регистр, пунктуация и ё/е не учитываются.\n"
                  "Неточных по фразам — число расхождений из 3 попыток по каждому заданию.\n"
                  "МиБ — рабочий набор / частная память / пик рабочего набора / видеопамять.\n")
        for i, phrase in enumerate(bench.PHRASES, 1):
            out.write(f"{i}. {phrase}\n")
        for index, (precision, warm) in enumerate(MODES, 1):
            name = f"{index}/{len(MODES)} — {precision}, {warm}"
            log.info("%s", name)
            data = bench.worker("-", precision, warm, audio=payload)
            if "error" in data:
                log.warning("%s", data["error"])
            else:
                results.append(data)
                log.info("Точно %d/%d, WER %.2f%%", data["exact"], len(bench.PHRASES) * 3,
                         data["wer"])
            out.write(f"\n{name}\n{bench.summary(data)}\n")
            out.flush()
        if len(results) != 2:
            log.warning("Сравнение неполное. Смотри причину в отчёте.")
            return 1
        delta = changes(*results)
        out.write(f"\nfloat16 → int8_float16\n{delta}\n")
        log.info("%s", delta)
    return 0


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if sys.platform != "win32":
        log.error("Замер доступен в Windows.")
        return 1
    report = bench.ROOT / "data" / "probes" / datetime.now().strftime("whisper_mic_%Y%m%d_%H%M%S.txt")
    try:
        report.parent.mkdir(parents=True, exist_ok=True)
        status = compare(Recorder(), report)
        log.info("Отчёт — %s", report.relative_to(bench.ROOT))
        return status
    except (KeyboardInterrupt, EOFError):
        log.info("Замер отменён.")
    except Exception as exc:
        log.error("Не удалось завершить замер (%s). Проверь микрофон и доступ к нему.",
                  type(exc).__name__)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
