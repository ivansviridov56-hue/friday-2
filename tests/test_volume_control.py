"""Tests for master volume step math and clamping."""

from __future__ import annotations

from friday.volume_control import VolumeReading, clamp_percent, step_volume


def test_clamp_percent() -> None:
    assert clamp_percent(-5) == 0
    assert clamp_percent(0) == 0
    assert clamp_percent(42) == 42
    assert clamp_percent(150) == 100


def test_step_volume_up_down_and_unmute() -> None:
    assert step_volume(VolumeReading(40, False), "up") == VolumeReading(42, False)
    assert step_volume(VolumeReading(40, False), "down") == VolumeReading(38, False)
    assert step_volume(VolumeReading(99, False), "up") == VolumeReading(100, False)
    assert step_volume(VolumeReading(1, False), "down") == VolumeReading(0, False)
    # Volume up/down unmutes automatically
    assert step_volume(VolumeReading(30, True), "up") == VolumeReading(32, False)
    assert step_volume(VolumeReading(30, True), "down") == VolumeReading(28, False)


def test_step_volume_mute_toggles_preserving_percent() -> None:
    assert step_volume(VolumeReading(64, False), "mute") == VolumeReading(64, True)
    assert step_volume(VolumeReading(64, True), "mute") == VolumeReading(64, False)
    assert step_volume(VolumeReading(64, False), "other") is None


def test_win32_volume_controller_initializes_com_per_thread() -> None:
    import threading
    from friday.volume_control import Win32VolumeController

    init_threads: list[int] = []

    class _FakeOle32:
        class _Fn:
            def __init__(self, cb):
                self._cb = cb
                self.argtypes = None
                self.restype = None

            def __call__(self, *args):
                return self._cb(*args)

        def __init__(self) -> None:
            self.CoInitializeEx = self._Fn(self._co_init)
            self.CoCreateInstance = self._Fn(lambda *_a: -1)
            self.CoTaskMemFree = self._Fn(lambda *_a: None)

        def _co_init(self, *_args) -> int:
            init_threads.append(threading.get_ident())
            return 0

    ctrl = Win32VolumeController()
    ctrl._ole32 = _FakeOle32()  # type: ignore[assignment]

    barrier = threading.Barrier(2)

    def worker() -> None:
        barrier.wait(timeout=2.0)
        ctrl.read()
        ctrl.read()

    t1 = threading.Thread(target=worker)
    t2 = threading.Thread(target=worker)
    t1.start()
    t2.start()
    t1.join()
    t2.join()

    assert len(init_threads) == 2
    assert len(set(init_threads)) == 2
