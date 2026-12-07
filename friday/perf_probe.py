"""Optional page performance probe (FRIDAY_PERF=1), used to find where the page stutters.

The page script (ui/perf_probe.js) only collects timings of long frames, hover and click
into a buffer. Python pulls the buffer every couple of seconds and writes it to the log,
so the probe never calls into Python from the page (that call could itself add a stutter).
No track names or other personal text are collected.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable, Mapping
from pathlib import Path

logger = logging.getLogger(__name__)

PROBE_JS = (Path(__file__).resolve().parent / "ui" / "perf_probe.js").read_text(encoding="utf-8")
DRAIN_JS = "window.__fridayPerf ? window.__fridayPerf.drain() : ''"
POLL_SECONDS = 2.0


def perf_enabled(env: Mapping[str, str]) -> bool:
    return env.get("FRIDAY_PERF", "").strip() == "1"


class PerfProbe:
    def __init__(self, evaluate_js: Callable[[str], object]) -> None:
        self._evaluate_js = evaluate_js
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def install(self) -> None:
        """Put the collector into the page (call after every page load)."""
        try:
            self._evaluate_js(PROBE_JS)
        except Exception:
            logger.debug("perf: install failed", exc_info=True)

    def poll_once(self) -> None:
        try:
            text = self._evaluate_js(DRAIN_JS)
        except Exception:
            return
        if not isinstance(text, str):
            return
        for line in text.splitlines():
            if line.strip():
                logger.info("perf: %s", line)

    def on_loaded(self) -> None:
        self.install()
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, name="perf-probe", daemon=True)
            self._thread.start()

    def close(self) -> None:
        self._stop.set()

    def _run(self) -> None:
        while not self._stop.wait(POLL_SECONDS):
            self.poll_once()
