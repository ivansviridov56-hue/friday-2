"""Isolated shape and idle probe. Run python -m friday.gigaam_latency."""
from __future__ import annotations

import json
import logging
import subprocess
import sys
from collections.abc import Callable, Iterator
from contextlib import redirect_stdout
from datetime import datetime
from statistics import median
from time import perf_counter, sleep

import numpy as np

from friday.gigaam_mic import GigaAM, PYTHON
from friday.live_stt import ROOT, SAMPLE_RATE, _speech_clip

log = logging.getLogger(__name__)
FIXED = 3 * SAMPLE_RATE


class TimedModel(GigaAM):
    """Synchronize stage boundaries in this probe only."""

    def measure(self, audio: np.ndarray) -> tuple[str, list[float]]:
        with self.torch.inference_mode():
            start = perf_counter()
            wav = self.torch.from_numpy(audio).unsqueeze(0).to(self.device)
            lengths = self.torch.tensor([audio.size], device=self.device)
            self.torch.cuda.synchronize()
            sent = perf_counter()
            encoded, sizes = self.model(wav, lengths)
            self.torch.cuda.synchronize()
            encoded_at = perf_counter()
            text = self._text(encoded, sizes)
            self.torch.cuda.synchronize()
            end = perf_counter()
        return text, [1000 * dt for dt in (sent-start, encoded_at-sent, end-encoded_at)]


def cases(clip: np.ndarray) -> Iterator[tuple[str, np.ndarray, int]]:
    # Use 30 ms multiples like SpeechSegmenter. Revisit three lengths.
    lengths = (87, 74, 90, 90, 87, 97, 74)
    if not 0 < clip.size <= min(lengths) * 480:
        raise ValueError("Unexpected sample length")
    fixed = np.pad(clip, (0, FIXED - clip.size))
    for index, frames in enumerate(lengths):
        pair = [("native", fixed[:frames * 480], 0), ("fixed", fixed, 0)]
        yield from (pair[::-1] if index % 2 else pair)
    for delay in (10, 30, 0):
        yield "idle", fixed, delay


def run(model: TimedModel, clip: np.ndarray, pause: Callable = sleep) -> list[dict]:
    trials = list(cases(clip))
    model.measure(np.zeros(FIXED, np.float32))
    reference, _ = model.measure(trials[-1][1])
    rows = []
    for label, audio, delay in trials:
        if delay:
            pause(delay)
        text, times = model.measure(audio)
        rows.append(dict(mode=label, samples=audio.size, delay=delay,
                         match=bool(reference.strip()) and text == reference, ms=times))
    return rows


def summary(rows: list[dict]) -> str:
    lines = ["GigaAM v4 E2E | одна синтетическая фраза | время в мс",
             "Режим   Длина,с Пауза,с Ввод  Энкодер Декодер Всего Совпадение"]
    for row in rows:
        a, b, c = row["ms"]
        lines.append(f"{row['mode']:7} {row['samples']/SAMPLE_RATE:6.2f} {row['delay']:7} "
                     f"{a:6.1f} {b:7.1f} {c:7.1f} {a+b+c:7.1f} "
                     + ("да" if row["match"] else "нет"))
    for mode in ("native", "fixed"):
        values = [sum(r["ms"]) for r in rows if r["mode"] == mode]
        lines.append(f"{mode} медиана {median(values):.1f} мс, максимум {max(values):.1f} мс")
    lines.append(f"Совпадений с первым распознаванием 3 с — {sum(r['match'] for r in rows)}/{len(rows)}")
    return "\n".join(lines)


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        if sys.argv[1:] == ["--worker"]:
            clip = np.frombuffer(sys.stdin.buffer.read(), dtype=np.float32).copy()
            with redirect_stdout(sys.stderr):
                result = run(TimedModel(live_e2e=True), clip)
            sys.stdout.buffer.write(json.dumps(result).encode("ascii") + b"\n")
            return 0
        if not PYTHON.is_file():
            log.error("Не найден интерпретатор data/gigaam-env.")
            return 1
        from friday.tts_silero import SileroVoice
        log.info("Проверка без микрофона. В конце будут паузы 10 и 30 секунд.")
        sample = _speech_clip(lambda _: SileroVoice().synthesize("Пятница, включи музыку."))
        child = subprocess.run([str(PYTHON), "-E", "-m", "friday.gigaam_latency", "--worker"],
                               cwd=ROOT, input=sample.tobytes(), stdout=subprocess.PIPE,
                               check=True, timeout=240)
        report = summary(json.loads(child.stdout.splitlines()[-1]))
        log.info("%s", report)
        path = ROOT / "data" / "probes" / datetime.now().strftime("latency_%Y%m%d_%H%M%S.txt")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(report + "\n", encoding="utf-8")
        log.info("Отчёт — %s", path.relative_to(ROOT))
        return 0
    except KeyboardInterrupt:
        log.info("Замер отменён.")
    except Exception as exc:
        log.error("Ошибка замера — %s", type(exc).__name__)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
