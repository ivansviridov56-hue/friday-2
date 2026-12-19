"""Compare GigaAM v4 RNNT and Friday's Whisper on identical in-memory takes."""
from __future__ import annotations

import io
import json
import logging
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

from friday import whisper_memory as bench
from friday import whisper_mic as mic
from friday.recorder import Recorder

log = logging.getLogger(__name__)
PYTHON = bench.ROOT / "data" / "gigaam-env" / "Scripts" / "python.exe"
WHISPER = "Whisper large-v3-turbo, float16, VAD"
GIGA = "GigaAM v4 RNN-T, E2E, FP16 encoder, без внешнего VAD"


class GigaAM:
    """Load Torch only in the isolated interpreter. Accept mono 16 kHz samples."""

    live_e2e = False

    def __init__(self, *, live_e2e: bool = False) -> None:
        self.live_e2e = live_e2e
        import torch
        import gigaam

        if not torch.cuda.is_available():
            raise CudaUnavailable
        self.torch = torch
        self.device = "cuda"
        self.model = gigaam.load_model("v4_rnnt", device=self.device, fp16_encoder=True,
                                       use_flash=False)

    def _text(self, encoded: object, sizes: object) -> str:
        # The pinned dual-head API runs both decoders. Keep the comparison
        # probe unchanged and skip the unused raw transcript only in live use.
        model = self.model
        if self.live_e2e:
            try:
                return model._decode_head(
                    model.heads["e2e"], model.decodings["e2e"], encoded, sizes
                )[0][0]
            except (AttributeError, KeyError, TypeError):
                # An incompatible revision can still use the public decoder.
                self.live_e2e = False
        return model.decode(encoded, sizes)["e2e"][0]

    def transcribe(self, audio: np.ndarray) -> str:
        # The file-based transcribe API wraps the same forward and decode calls.
        with self.torch.inference_mode():
            wav = self.torch.from_numpy(audio).unsqueeze(0).to(self.device)
            lengths = self.torch.tensor([audio.size], device=self.device)
            encoded, sizes = self.model(wav, lengths)
            text = self._text(encoded, sizes)
            self.torch.cuda.synchronize()
            return text


class CudaUnavailable(RuntimeError):
    pass


def trial(payload: bytes | None) -> dict:
    stage = "загрузка GigaAM"
    try:
        model = GigaAM()
        if payload is None:
            stage = "проверка на тишине"
            model.transcribe(np.zeros(bench.SAMPLE_RATE * 3, np.float32))
            return {"ready": True}
        stage = "чтение записей"
        with np.load(io.BytesIO(payload), allow_pickle=False) as data:
            clips = [data[f"arr_{i}"] for i in range(len(bench.PHRASES) + 2)]
        stage = "распознавание GigaAM"
        return bench.benchmark(model, clips, "speech")
    except CudaUnavailable:
        return {"error": "CUDA недоступна в окружении GigaAM. Проверь драйвер и сборку Torch."}
    except ModuleNotFoundError as exc:
        return {"error": f"{stage} — отсутствует модуль {exc.name}"}
    except Exception as exc:
        return {"error": f"{stage} — {type(exc).__name__}"}


def worker(payload: bytes | None = None) -> dict:
    check = payload is None
    try:
        result = subprocess.run(
            [str(PYTHON), "-E", "-m", "friday.gigaam_mic", "--check" if check else "--worker"],
            input=payload or b"", cwd=bench.ROOT, stdout=subprocess.PIPE,
            stderr=None if check else subprocess.DEVNULL, check=True,
            timeout=1800 if check else 600,
        )
        return json.loads(result.stdout.splitlines()[-1])
    except FileNotFoundError:
        return {"error": "Установи requirements-gigaam.txt в data/gigaam-env."}
    except (OSError, ValueError, IndexError, subprocess.SubprocessError) as exc:
        return {"error": f"Процесс GigaAM — {type(exc).__name__}"}


def compare(recorder: Recorder, report: Path) -> int:
    log.info("Проверка GigaAM на CUDA. При первом запуске загрузится модель (~486 МБ).")
    check = worker()
    if not check.get("ready"):
        log.error("%s", check.get("error", "Проверка GigaAM не пройдена"))
        return 1
    log.info("Читай без обращения к Пятнице после «Говори сейчас». Ctrl+C — отмена. "
             "Записи и распознанный текст не сохраняются.")
    phrases = (bench.WARM, bench.FIRST, *bench.PHRASES)
    clips = []
    for i, phrase in enumerate(phrases, 1):
        log.info("%d/%d", i, len(phrases))
        clips.append(mic.record(recorder, phrase, 5 if i <= 6 else 10))
    with io.BytesIO() as buffer:
        np.savez(buffer, *clips)
        payload = buffer.getvalue()

    log.info("Микрофон закрыт. Идёт сравнение.")
    results = []
    with report.open("x", encoding="utf-8") as out:
        out.write("CUDA. Одни записи. Прогрев речью у обеих моделей.\n"
                  f"Прогрев — {bench.WARM}\nПервая команда отдельно — {bench.FIRST}\n"
                  "8 записей × 3 повтора. WER и совпадения без регистра, пунктуации и ё/е.\n"
                  "Неточных по фразам — число ошибок из трёх попыток по каждому заданию.\n"
                  "МиБ — рабочий набор / частная память / пик рабочего набора / видеопамять.\n")
        for i, phrase in enumerate(bench.PHRASES, 1):
            out.write(f"{i}. {phrase}\n")
        for name in (WHISPER, GIGA):
            log.info("%s", name)
            data = (bench.worker("-", "float16", "speech", audio=payload)
                    if name == WHISPER else worker(payload))
            out.write(f"\n{name}\n{bench.summary(data)}\n")
            out.flush()
            if "error" in data:
                log.error("%s", data["error"])
            else:
                log.info("WER %.2f%%", data["wer"])
                results.append(data)
        if len(results) != 2:
            log.error("Сравнение неполное.")
            return 1
        delta = mic.changes(*results)
        out.write(f"\nWhisper → GigaAM\n{delta}\n")
        log.info("Whisper → GigaAM\n%s", delta)
    return 0


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if sys.platform != "win32":
        log.error("Замер доступен в Windows.")
        return 1
    if sys.argv[1:] in (["--worker"], ["--check"]):
        result = trial(None if sys.argv[1] == "--check" else sys.stdin.buffer.read())
        sys.stdout.write("\n" + json.dumps(result) + "\n")
        return 0
    report = bench.ROOT / "data" / "probes" / datetime.now().strftime("gigaam_%Y%m%d_%H%M%S.txt")
    try:
        report.parent.mkdir(parents=True, exist_ok=True)
        status = compare(Recorder(), report)
        if report.exists():
            log.info("Отчёт — %s", report.relative_to(bench.ROOT))
        return status
    except (KeyboardInterrupt, EOFError):
        log.info("Замер отменён.")
    except Exception as exc:
        log.error("Ошибка замера — %s", type(exc).__name__)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
