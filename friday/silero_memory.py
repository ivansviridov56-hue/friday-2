"""Compare CPU Silero settings in fresh processes without changing app defaults."""
from __future__ import annotations

import hashlib
import json
import logging
import os
import subprocess
import sys
from contextlib import nullcontext
from datetime import datetime
from statistics import median
from time import perf_counter, sleep
from typing import Any

from friday.startup_memory import ROOT, memory

log = logging.getLogger(__name__)
PHRASES = (
    "Доброе утро.",
    "В Мозыре сегодня двадцать один градус тепла.",
    "Я составила список дел на завтра. Сначала зайдём в библиотеку, а потом поедем домой.",
)
MODES = ("normal", "inference", "cache32", "both", "normal")


def environment(mode: str) -> dict[str, str]:
    """Set cache limits before the child imports PyTorch."""
    env = os.environ.copy()
    if mode in ("cache32", "both"):
        env["ONEDNN_PRIMITIVE_CACHE_CAPACITY"] = "32"
        env["DNNL_PRIMITIVE_CACHE_CAPACITY"] = "32"
    return env


def benchmark(voice: Any, warm: str) -> dict:
    loaded = memory()
    start = perf_counter()
    voice.synthesize(warm)
    warm_ms = (perf_counter() - start) * 1000
    warmed = memory()
    hashes = []
    rounds = []
    for _ in range(3):
        elapsed = 0.0
        for phrase in PHRASES:
            start = perf_counter()
            wav = voice.synthesize(phrase)
            elapsed += perf_counter() - start
            hashes.append(hashlib.sha256(wav).hexdigest())
            del wav
        rounds.append(elapsed * 1000)
    active = memory()
    sleep(10)
    return dict(loaded=loaded, warmed=warmed, active=active, idle=memory(),
                warm_ms=warm_ms, rounds=rounds, hashes=hashes)


def _worker(mode: str) -> dict:
    import random

    import numpy as np
    import torch

    from friday.tts_silero import SileroVoice, WARM_UP_TEXT

    random.seed(42)
    np.random.seed(42)
    torch.manual_seed(42)
    voice = SileroVoice()
    voice._get_model()
    context = torch.inference_mode() if mode in ("inference", "both") else nullcontext()
    with context:
        result = benchmark(voice, WARM_UP_TEXT)
    result["torch"] = str(torch.__version__)
    result["mkldnn"] = bool(torch.backends.mkldnn.enabled)
    return result


def run_worker(mode: str) -> dict:
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "friday.silero_memory", "--worker", mode],
            cwd=ROOT, env=environment(mode), timeout=180, capture_output=True, check=True,
        )
        return json.loads(proc.stdout.splitlines()[-1])
    except (OSError, subprocess.SubprocessError, ValueError, IndexError) as exc:
        return {"error": type(exc).__name__}


def match(reference: list[str] | None, hashes: list[str]) -> str:
    if not reference or len(reference) != len(hashes):
        return "н/д"
    equal = sum(a == b for a, b in zip(reference, hashes))
    return f"{equal}/{len(reference)}"


def summary(mode: str, data: dict, reference: list[str] | None) -> str:
    if "error" in data:
        return f"{mode} — ошибка {data['error']}"
    readings = " → ".join(f"{data[key][0]:.2f}/{data[key][1]:.2f}"
                          for key in ("loaded", "warmed", "active", "idle"))
    times = ", ".join(f"{ms:.1f}" for ms in data["rounds"])
    return (
        f"{mode} | PyTorch {data['torch']} | MKLDNN {data['mkldnn']}\n"
        f"Память {readings}\n"
        f"Прогрев {data['warm_ms']:.1f} мс | Серии {times} мс | "
        f"Медиана {median(data['rounds']):.1f} мс | WAV {match(reference, data['hashes'])}"
    )


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if sys.platform != "win32":
        log.error("Замер доступен в Windows.")
        return 1
    if len(sys.argv) == 3 and sys.argv[1] == "--worker" and sys.argv[2] in MODES:
        try:
            data = _worker(sys.argv[2])
        except Exception as exc:
            data = {"error": type(exc).__name__}
        sys.stdout.write("\n" + json.dumps(data) + "\n")
        return 0

    path = ROOT / "data" / "probes" / datetime.now().strftime("silero_%Y%m%d_%H%M%S.txt")
    reference = None
    failed = False
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf-8") as out:
            out.write("Silero v5_ru, kseniya, 48000 Гц. Три серии по три фразы.\n"
                      "Рабочий набор / частная выделенная память, МиБ.\n"
                      "Загрузка → прогрев → конец серий → 10 с покоя.\n"
                      "WAV — совпадения с первым normal. cache32 — запрос лимита oneDNN.\n")
            for index, mode in enumerate(MODES, 1):
                log.info("%d/%d — %s", index, len(MODES), mode)
                data = run_worker(mode)
                failed |= "error" in data
                line = summary(mode, data, reference)
                if index == 1:
                    reference = data.get("hashes")
                out.write("\n" + line + "\n")
                out.flush()
                log.info("%s", line)
    except OSError as exc:
        log.error("Не удалось записать отчёт (%s)", type(exc).__name__)
        return 1
    log.info("Отчёт — %s", path.relative_to(ROOT))
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
