"""Measure a running Friday desktop session with Windows CIM. No new dependencies.

Run python -m friday.resource_probe in a second terminal. The report contains
aggregated counters, never command lines, titles, audio or conversation content.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import subprocess
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from statistics import mean

log = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parent.parent
NAMES = {"app": "Пятница", "island": "Остров", "web": "WebView2", "total": "Всего"}
STEPS = (
    ("Покой", "Сверни главное окно Пятницы и оставь его свёрнутым на все четыре этапа. "
              "Поставь музыку на паузу и оставь остров в покое."),
    ("Музыка", "Включи музыку и оставь остров свёрнутым."),
    ("Плеер", "Оставь музыку включённой. Открой и держи открытой панель плеера на острове. "
              "Главное окно Пятницы не разворачивай."),
    ("Голос", "Закрой панель плеера на острове и поставь музыку на паузу. "
              "После Enter задай Пятнице вопрос голосом."),
)
Metrics = tuple[float | None, float, float | None]


def snapshots(count: int) -> list[dict]:
    """Collect a baseline and count intervals in one PowerShell process."""
    if not 1 <= count <= 60:
        raise ValueError("Число интервалов должно быть от 1 до 60.")
    source = Path(__file__).with_name("resource_sample.ps1").read_text(encoding="ascii")
    proc = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
         f"$count = {count}\n" + source],
        capture_output=True, timeout=30 + 4 * count,
    )
    if proc.returncode:
        raise ValueError("Не удалось прочитать счётчики процессов Windows через CIM.")
    frames = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
    if not frames:
        raise ValueError("Windows не вернула измерений.")
    if len(frames) != count + 1:
        groups(frames[-1]["rows"])
        raise ValueError("Замер прерван. Проверь, что Пятница запущена.")
    return frames


def groups(rows: list[dict]) -> dict[int, str]:
    """Follow only the Friday tree, including Python virtual environment wrappers."""
    by_id = {p["pid"]: p for p in rows}
    roots = set()
    selected = {}
    for p in rows:
        ancestor = p
        seen = set()
        root = None
        while ancestor and ancestor["pid"] not in seen:
            seen.add(ancestor["pid"])
            if ancestor["role"] == "app":
                root = ancestor["pid"]
            parent = by_id.get(ancestor["parent"])
            if not parent or parent["born"] > ancestor["born"]:
                break
            ancestor = parent
        if root is not None:
            roots.add(root)
            selected[p["pid"]] = p["role"]
    if not roots:
        raise ValueError("Запусти Пятницу и дождись готовности, затем повтори замер.")
    if len(roots) != 1:
        raise ValueError("Найдено несколько экземпляров Пятницы. Оставь один.")
    return selected


def measure(before: dict, after: dict, cores: int) -> dict[str, Metrics]:
    """CPU as machine share, summed working sets in MiB and busiest GPU engine."""
    elapsed = after["t"] - before["t"]
    if elapsed <= 0 or cores < 1:
        raise ValueError("Неверный интервал измерения.")
    old, new = (groups(f["rows"]) for f in (before, after))
    prev = {p["pid"]: p for p in before["rows"] if p["pid"] in old}
    curr = {p["pid"]: p for p in after["rows"] if p["pid"] in new}
    stable = {pid for pid in prev.keys() & curr.keys()
              if old[pid] == new[pid] and prev[pid]["born"] == curr[pid]["born"]}
    if not any(new[pid] == "app" for pid in stable):
        raise ValueError("Пятница перезапустилась во время замера.")
    results = {}
    for role in NAMES:
        ids = {pid for pid in new if role == "total" or new[pid] == role}
        if not ids:
            continue
        old_ids = {pid for pid in old if role == "total" or old[pid] == role}
        cpu = None
        if ids == old_ids and ids <= stable:
            seconds = sum(curr[i]["cpu"] - prev[i]["cpu"] for i in ids)
            cpu = 100 * seconds / (elapsed * cores)
        ram = sum(curr[i]["ram"] for i in ids) / 2**20
        engines = defaultdict(float)
        for pid, engine, usage in after["gpu"]:
            if pid in ids and pid in stable:
                engines[engine] += usage
        gpu = min(100.0, max(engines.values())) if engines else None
        results[role] = (cpu, ram, gpu)
    return results


def report(samples: list[dict[str, Metrics]]) -> str:
    """Format averages and sampled peaks. Missing counters never become zero."""
    def pair(values: list[float | None]) -> str:
        valid = [v for v in values if v is not None]
        if not valid:
            return "н/д"
        suffix = f" ({len(valid)}/{len(samples)})" if len(valid) < len(samples) else ""
        return f"{mean(valid):.2f}/{max(valid):.2f}{suffix}"

    lines = ["Среднее / максимум по замерам"]
    for role, name in NAMES.items():
        rows = [s[role] for s in samples if role in s]
        if rows:
            cpu, ram, gpu = (pair(list(col)) for col in zip(*rows))
            lines.append(f"{name} | CPU % {cpu} | ОЗУ МиБ {ram} | GPU % {gpu}")
        elif role == "island":
            lines.append("Остров | процесс не найден")
    return "\n".join(lines)


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=int, default=10)
    args = parser.parse_args()
    if sys.platform != "win32":
        log.error("Замер доступен в Windows.")
        return 1
    cores = os.cpu_count() or 1
    path = ROOT / "data" / "probes" / datetime.now().strftime("resources_%Y%m%d_%H%M%S.txt")
    header = (f"Логических процессоров: {cores}. ОЗУ — сумма рабочих наборов, "
              "общие страницы могут учитываться несколько раз. GPU — самый занятый "
              "движок. н/д — нет данных.\n")
    try:
        for index, (title, instruction) in enumerate(STEPS):
            log.info("\n%d/%d. %s", index + 1, len(STEPS), instruction)
            input("Нажми Enter для начала замера. ")
            log.info("Идёт замер (%d интервалов)...", args.samples)
            frames = snapshots(args.samples)
            samples = [measure(a, b, cores) for a, b in zip(frames, frames[1:])]
            elapsed = frames[-1]["t"] - frames[0]["t"]
            block = f"\n{title} ({elapsed:.1f} с)\n{report(samples)}\n"
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("x" if index == 0 else "a", encoding="utf-8") as out:
                out.write((header if index == 0 else "") + block)
            log.info("%s", block)
            log.info("Отчёт: %s", path.relative_to(ROOT))
    except subprocess.TimeoutExpired:
        log.error("Превышено время ожидания Windows.")
        return 1
    except (ValueError, OSError) as exc:
        log.error("%s", exc)
        return 1
    except (EOFError, KeyboardInterrupt):
        log.info("Замер остановлен.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
