import math
import threading

import numpy as np

from friday.music_spectrum import SpectrumFrame
from friday.ym_audio import YandexAudioWatcher, should_capture_audio


def _loud_pcm(freq: float = 80.0, amp: float = 0.4, seconds: float = 0.06) -> bytes:
    n = int(48000 * seconds)
    t = np.arange(n, dtype=np.float32) / 48000
    mono = amp * np.sin(2.0 * math.pi * freq * t)
    return np.column_stack([mono, mono]).astype("<f4").tobytes()


class _FakeCapture:
    def __init__(self, pid: int, on_data) -> None:
        self.pid = pid
        self._on_data = on_data
        self.is_running = False
        self.closed = False

    def start(self) -> None:
        self.is_running = True

    def close(self) -> None:
        self.is_running = False
        self.closed = True

    def push(self, pcm: bytes) -> None:
        self._on_data(pcm, len(pcm) // 8)


def test_disabled_by_default_never_opens_capture() -> None:
    opened: list[int] = []

    def open_cap(pid, on_data):
        opened.append(pid)
        return _FakeCapture(pid, on_data)

    watcher = YandexAudioWatcher(
        lambda _f: None,
        enabled=False,
        find_pid=lambda: 1234,
        open_capture=open_cap,
        poll_interval=0.005,
        pid_interval=0.01,
    )
    watcher.start()
    try:
        threading.Event().wait(0.05)
        assert opened == []
    finally:
        watcher.close()


def test_enable_disable_and_pause_lifecycle() -> None:
    frames: list[SpectrumFrame] = []
    got_bass = threading.Event()
    got_inactive = threading.Event()
    caps: list[_FakeCapture] = []
    attached = threading.Event()

    def on_spec(frame: SpectrumFrame) -> None:
        frames.append(frame)
        if frame.active and frame.bass > 0.2:
            got_bass.set()
        elif not frame.active and got_bass.is_set():
            got_inactive.set()

    def open_cap(pid, on_data):
        cap = _FakeCapture(pid, on_data)
        caps.append(cap)
        attached.set()
        return cap

    watcher = YandexAudioWatcher(
        on_spec,
        enabled=False,
        find_pid=lambda: 777,
        open_capture=open_cap,
        poll_interval=0.005,
        pid_interval=0.02,
    )
    watcher.start()
    try:
        watcher.set_enabled(True)
        assert attached.wait(1.0)
        caps[-1].push(_loud_pcm())
        assert got_bass.wait(1.0)
        assert any(f.active and f.bass > 0.2 for f in frames)

        # No more chunks -> decays and sends inactive once, then stops emitting
        assert got_inactive.wait(1.5)
        count_at_pause = len(frames)
        threading.Event().wait(0.05)
        assert len(frames) == count_at_pause
        assert frames[-1].active is False

        # Re-trigger loud, then disable -> closes capture and emits inactive
        got_bass.clear()
        got_inactive.clear()
        caps[-1].push(_loud_pcm())
        assert got_bass.wait(1.0)
        watcher.set_enabled(False)
        assert got_inactive.wait(1.0)
        assert caps[-1].closed is True
    finally:
        watcher.close()


def test_pid_change_and_failing_listener_recover() -> None:
    pid_box = [100]
    caps: list[_FakeCapture] = []
    attached_second = threading.Event()
    calls = [0]

    def open_cap(pid, on_data):
        if pid == 100 and len(caps) == 0:
            cap = _FakeCapture(pid, on_data)
            caps.append(cap)
            return cap
        cap = _FakeCapture(pid, on_data)
        caps.append(cap)
        if pid == 200:
            attached_second.set()
        return cap

    def broken_listener(_frame: SpectrumFrame) -> None:
        calls[0] += 1
        raise RuntimeError("boom")

    watcher = YandexAudioWatcher(
        broken_listener,
        enabled=True,
        find_pid=lambda: pid_box[0],
        open_capture=open_cap,
        poll_interval=0.005,
        pid_interval=0.015,
    )
    watcher.start()
    try:
        threading.Event().wait(0.04)
        assert len(caps) == 1
        caps[0].push(_loud_pcm())
        threading.Event().wait(0.03)
        assert calls[0] >= 1

        pid_box[0] = 200
        assert attached_second.wait(1.0)
        assert caps[0].closed is True
        assert caps[-1].pid == 200
    finally:
        watcher.close()


def test_close_without_start_and_double_close_are_safe() -> None:
    watcher = YandexAudioWatcher(lambda _f: None)
    watcher.close()
    watcher.start()
    watcher.close()
    watcher.close()


def test_should_capture_audio_matrix() -> None:
    assert should_capture_audio("wave", "dot", "off") is False
    assert should_capture_audio("wave", "dot", "groove") is False
    assert should_capture_audio("wave", "eyes", "off") is False
    assert should_capture_audio("wave", "eyes", "weird") is False
    for style in ("groove", "nod", "sway", "bounce"):
        assert should_capture_audio("wave", "eyes", style) is True
    assert should_capture_audio("bars", "dot", "off") is True
    assert should_capture_audio("pulse", "eyes", "off") is True
