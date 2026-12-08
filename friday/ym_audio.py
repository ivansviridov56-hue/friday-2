"""Captures Yandex Music process audio and publishes smoothed spectrum frames."""

from __future__ import annotations

import ctypes
import logging
import sys
import threading
import time
from collections import deque
from collections.abc import Callable
from typing import Protocol

from friday.eye_groove import eye_music_or_default
from friday.island_edges import is_music_edge
from friday.music_spectrum import MusicSpectrum, SpectrumFrame

log = logging.getLogger(__name__)

YM_EXE_NAMES: tuple[str, ...] = ("Яндекс Музыка.exe", "YandexMusic.exe")
POLL_INTERVAL = 1.0 / 60.0
PID_CHECK_INTERVAL = 2.0
NUM_BANDS = 10


class AudioCapture(Protocol):
    @property
    def is_running(self) -> bool: ...
    def start(self) -> None: ...
    def close(self) -> None: ...


CaptureFactory = Callable[[int, Callable[[bytes, int], None]], AudioCapture]
PidFinder = Callable[[], int | None]


def find_ym_root_pid() -> int | None:
    """Return the root PID of Yandex Music on Windows, or None."""
    if sys.platform != "win32":
        return None
    from ctypes import wintypes

    class _ProcessEntry32W(ctypes.Structure):
        _fields_ = [
            ("dwSize", wintypes.DWORD),
            ("cntUsage", wintypes.DWORD),
            ("th32ProcessID", wintypes.DWORD),
            ("th32DefaultHeapID", ctypes.c_size_t),
            ("th32ModuleID", wintypes.DWORD),
            ("cntThreads", wintypes.DWORD),
            ("th32ParentProcessID", wintypes.DWORD),
            ("pcPriClassBase", ctypes.c_long),
            ("dwFlags", wintypes.DWORD),
            ("szExeFile", wintypes.WCHAR * 260),
        ]

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    snap = kernel32.CreateToolhelp32Snapshot(0x2, 0)
    if snap == ctypes.c_void_p(-1).value:
        return None
    wanted = {name.lower() for name in YM_EXE_NAMES}
    entries: list[tuple[int, int]] = []
    try:
        entry = _ProcessEntry32W()
        entry.dwSize = ctypes.sizeof(_ProcessEntry32W)
        ok = kernel32.Process32FirstW(snap, ctypes.byref(entry))
        while ok:
            if entry.szExeFile.lower() in wanted:
                entries.append(
                    (int(entry.th32ProcessID), int(entry.th32ParentProcessID))
                )
            ok = kernel32.Process32NextW(snap, ctypes.byref(entry))
    finally:
        kernel32.CloseHandle(snap)
    if not entries:
        return None
    all_pids = {pid for pid, _ in entries}
    roots = [pid for pid, ppid in entries if ppid not in all_pids]
    return (roots or [entries[0][0]])[0]


def _default_open_capture(
    pid: int, on_data: Callable[[bytes, int], None]
) -> AudioCapture:
    from proctap import ProcessAudioCapture

    return ProcessAudioCapture(pid, on_data=on_data)


def _silent_frame(num_bands: int = NUM_BANDS) -> SpectrumFrame:
    return SpectrumFrame((0.0,) * num_bands, 0.0, 0.0, 0.0, False)


def should_capture_audio(edge: str, look: str, eye_music: str) -> bool:
    """True when Yandex Music audio capture is needed by the edge or the eyes."""
    return is_music_edge(edge) or (
        look == "eyes" and eye_music_or_default(eye_music) != "off"
    )


def should_watch_silence(
    edge: str, look: str, eye_music: str, lyric_mode: str
) -> bool:
    """True when system 0%/mute should silence music reactions or lyrics."""
    return should_capture_audio(edge, look, eye_music) or lyric_mode != "off"


class YandexAudioWatcher:
    """Background watcher that streams Yandex Music spectrum frames while enabled."""

    def __init__(
        self,
        on_spectrum: Callable[[SpectrumFrame], None],
        enabled: bool = False,
        find_pid: PidFinder = find_ym_root_pid,
        open_capture: CaptureFactory = _default_open_capture,
        poll_interval: float = POLL_INTERVAL,
        pid_interval: float = PID_CHECK_INTERVAL,
    ) -> None:
        self._on_spectrum = on_spectrum
        self._find_pid = find_pid
        self._open_capture = open_capture
        self._poll_interval = poll_interval
        self._pid_interval = pid_interval
        self._cond = threading.Condition()
        self._enabled = bool(enabled)
        self._stopping = False
        self._started = False
        self._thread: threading.Thread | None = None
        self._chunks_lock = threading.Lock()
        self._chunks: deque[bytes] = deque(maxlen=24)
        self._spectrum = MusicSpectrum(num_bands=NUM_BANDS)
        self._tap: AudioCapture | None = None
        self._pid: int | None = None
        self._was_active = False
        self._last_pid_check = 0.0

    def start(self) -> None:
        with self._cond:
            if self._started:
                return
            self._started = True
            self._stopping = False
            self._thread = threading.Thread(
                target=self._run, name="ym-audio", daemon=True
            )
            self._thread.start()

    def set_enabled(self, enabled: bool) -> None:
        with self._cond:
            self._enabled = bool(enabled)
            self._cond.notify_all()

    def close(self) -> None:
        with self._cond:
            if not self._started:
                return
            self._stopping = True
            self._cond.notify_all()
            thread = self._thread
        if thread is not None:
            thread.join(timeout=2.0)
        with self._cond:
            self._started = False
            self._thread = None

    def _on_data(self, pcm: bytes, _frames: int) -> None:
        if pcm:
            with self._chunks_lock:
                self._chunks.append(pcm)

    def _drain_chunks(self) -> list[bytes]:
        with self._chunks_lock:
            items = list(self._chunks)
            self._chunks.clear()
            return items

    def _close_tap(self) -> None:
        tap, self._tap = self._tap, None
        self._pid = None
        if tap is not None:
            try:
                tap.close()
            except Exception:
                log.debug("ym_audio: failed to close capture", exc_info=True)

    def _emit(self, frame: SpectrumFrame) -> None:
        try:
            self._on_spectrum(frame)
        except Exception:
            log.exception("ym_audio: spectrum listener failed")

    def _refresh_tap(self, now: float) -> None:
        tap_dead = self._tap is not None and not self._tap.is_running
        if (
            not tap_dead
            and self._tap is not None
            and now - self._last_pid_check < self._pid_interval
        ):
            return
        if self._tap is None and now - self._last_pid_check < self._pid_interval:
            return
        self._last_pid_check = now
        try:
            pid = self._find_pid()
        except Exception:
            log.debug("ym_audio: find_pid failed", exc_info=True)
            pid = None
        if pid != self._pid or tap_dead:
            self._close_tap()
            if pid is not None:
                try:
                    tap = self._open_capture(pid, self._on_data)
                    tap.start()
                    self._tap = tap
                    self._pid = pid
                    log.info("ym_audio: attached to pid=%d", pid)
                except Exception:
                    log.warning(
                        "ym_audio: failed to attach to pid=%d", pid, exc_info=True
                    )

    def _run(self) -> None:
        last_step = time.monotonic()
        try:
            while True:
                with self._cond:
                    if self._stopping:
                        break
                    enabled = self._enabled
                    if not enabled and not self._was_active and self._tap is None:
                        self._cond.wait(timeout=0.5)
                        last_step = time.monotonic()
                        continue

                if not enabled:
                    self._close_tap()
                    self._drain_chunks()
                    self._spectrum = MusicSpectrum(num_bands=NUM_BANDS)
                    self._last_pid_check = 0.0
                    if self._was_active:
                        self._was_active = False
                        self._emit(_silent_frame())
                    continue

                now = time.monotonic()
                self._refresh_tap(now)
                for chunk in self._drain_chunks():
                    self._spectrum.feed(chunk)
                dt = now - last_step
                last_step = now
                frame = self._spectrum.step(dt)
                if frame.active or self._was_active:
                    self._emit(frame)
                    self._was_active = frame.active

                wait_for = (
                    self._poll_interval
                    if (self._tap is not None or self._was_active)
                    else min(0.25, self._pid_interval)
                )
                with self._cond:
                    if not self._stopping and self._enabled:
                        self._cond.wait(timeout=wait_for)
        finally:
            self._close_tap()
