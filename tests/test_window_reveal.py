"""The cloaked window is revealed once: when it is ready, on request or by timeout."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from friday.window_reveal import SETTLE_DELAY, TIMEOUT, WindowReveal


class FakeTimer:
    def __init__(self, delay: float, action: Callable[[], object]) -> None:
        self.delay = delay
        self.action = action
        self.daemon = False
        self.started = False
        self.cancelled = False

    def start(self) -> None:
        self.started = True

    def cancel(self) -> None:
        self.cancelled = True

    def fire(self) -> None:
        assert self.started and not self.cancelled
        self.action()


class Rig:
    def __init__(self, results: list[bool] | None = None, wait_for_assistant: bool = False) -> None:
        self.calls = 0
        self.now = 100.0
        self.timers: list[FakeTimer] = []
        self._results = results or []
        self.reveal = WindowReveal(
            self._uncloak, self._timer, wait_for_assistant=wait_for_assistant, clock=lambda: self.now
        )

    def _uncloak(self) -> bool:
        self.calls += 1
        return self._results.pop(0) if self._results else True

    def _timer(self, delay: float, action: Callable[[], object]) -> FakeTimer:
        timer = FakeTimer(delay, action)
        self.timers.append(timer)
        return timer


def test_arm_starts_only_the_safety_timer() -> None:
    rig = Rig()
    rig.reveal.arm(True)
    assert [t.delay for t in rig.timers] == [TIMEOUT]
    assert rig.timers[0].started and rig.timers[0].daemon
    assert rig.calls == 0


def test_ready_reveals_after_the_settle_delay() -> None:
    rig = Rig()
    rig.reveal.arm(True)
    rig.reveal.ready()
    assert rig.calls == 0
    assert rig.timers[1].delay == SETTLE_DELAY
    rig.timers[1].fire()
    assert rig.calls == 1
    assert all(t.cancelled for t in rig.timers)


def test_second_ready_starts_no_new_timer() -> None:
    rig = Rig()
    rig.reveal.arm(True)
    rig.reveal.ready()
    rig.reveal.ready()
    assert len(rig.timers) == 2


def test_safety_timer_reveals_when_ready_never_comes() -> None:
    rig = Rig()
    rig.reveal.arm(True)
    rig.timers[0].fire()
    assert rig.calls == 1


def test_reveal_on_request_works_only_once() -> None:
    rig = Rig()
    rig.reveal.arm(True)
    assert rig.reveal.reveal() is True
    assert rig.reveal.reveal() is False
    rig.reveal.ready()
    assert rig.calls == 1
    assert len(rig.timers) == 1


def test_failed_cloak_needs_no_reveal() -> None:
    rig = Rig()
    rig.reveal.arm(False)
    rig.reveal.ready()
    assert rig.reveal.reveal() is False
    assert rig.calls == 0
    assert rig.timers == []


def test_failed_uncloak_can_be_retried() -> None:
    rig = Rig(results=[False, True])
    rig.reveal.arm(True)
    assert rig.reveal.reveal() is False
    assert rig.reveal.reveal() is True
    assert rig.calls == 2


def test_raising_uncloak_is_caught_and_can_be_retried() -> None:
    attempts: list[int] = []

    def uncloak() -> bool:
        attempts.append(1)
        if len(attempts) == 1:
            raise OSError("boom")
        return True

    reveal = WindowReveal(uncloak, FakeTimer)
    reveal.arm(True)
    assert reveal.reveal() is False
    assert reveal.reveal() is True


def test_ready_before_arm_is_remembered() -> None:
    rig = Rig()
    rig.reveal.ready()
    rig.reveal.arm(True)
    assert [t.delay for t in rig.timers] == [TIMEOUT, SETTLE_DELAY]


def test_close_cancels_timers_and_blocks_reveal() -> None:
    rig = Rig()
    rig.reveal.arm(True)
    rig.reveal.ready()
    rig.reveal.close()
    assert all(t.cancelled for t in rig.timers)
    assert rig.reveal.reveal() is False
    assert rig.calls == 0


def test_delays_are_sensible() -> None:
    # The page fades in for 0.5 s; that must finish while the window is still cloaked.
    assert SETTLE_DELAY >= 0.5
    assert SETTLE_DELAY < TIMEOUT <= 10


def test_waiting_window_is_not_revealed_by_the_page_alone() -> None:
    rig = Rig(wait_for_assistant=True)
    rig.reveal.arm(True)
    rig.reveal.ready()
    assert [t.delay for t in rig.timers] == [TIMEOUT]
    assert rig.calls == 0


def test_assistant_ready_after_the_page_only_waits_for_the_rest_of_the_settle_time() -> None:
    rig = Rig(wait_for_assistant=True)
    rig.reveal.arm(True)
    rig.reveal.ready()
    rig.now += 0.25
    rig.reveal.assistant_ready()
    assert rig.timers[1].delay == pytest.approx(SETTLE_DELAY - 0.25)
    rig.timers[1].fire()
    assert rig.calls == 1


def test_assistant_ready_long_after_the_page_reveals_at_once() -> None:
    rig = Rig(wait_for_assistant=True)
    rig.reveal.arm(True)
    rig.reveal.ready()
    rig.now += 3.0
    rig.reveal.assistant_ready()
    assert rig.timers[1].delay == 0.0


def test_page_ready_after_the_assistant_waits_the_full_settle_time() -> None:
    rig = Rig(wait_for_assistant=True)
    rig.reveal.arm(True)
    rig.reveal.assistant_ready()
    assert [t.delay for t in rig.timers] == [TIMEOUT]
    rig.reveal.ready()
    assert rig.timers[1].delay == SETTLE_DELAY


def test_both_ready_before_arm_are_remembered() -> None:
    rig = Rig(wait_for_assistant=True)
    rig.reveal.ready()
    rig.reveal.assistant_ready()
    rig.reveal.arm(True)
    assert [t.delay for t in rig.timers] == [TIMEOUT, SETTLE_DELAY]


def test_safety_timer_reveals_when_the_assistant_never_gets_ready() -> None:
    rig = Rig(wait_for_assistant=True)
    rig.reveal.arm(True)
    rig.reveal.ready()
    rig.timers[0].fire()
    assert rig.calls == 1


def test_assistant_ready_twice_starts_one_timer() -> None:
    rig = Rig(wait_for_assistant=True)
    rig.reveal.arm(True)
    rig.reveal.ready()
    rig.reveal.assistant_ready()
    rig.reveal.assistant_ready()
    assert len(rig.timers) == 2


def test_assistant_ready_is_harmless_without_waiting() -> None:
    rig = Rig()
    rig.reveal.arm(True)
    rig.reveal.assistant_ready()
    assert [t.delay for t in rig.timers] == [TIMEOUT]
    rig.reveal.ready()
    assert rig.timers[1].delay == SETTLE_DELAY


def test_voice_makes_the_window_wait_for_the_assistant() -> None:
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "friday"
    voice = (root / "voice.py").read_text(encoding="utf-8")
    window = (root / "window.py").read_text(encoding="utf-8")
    assert 'wait_for_assistant=True' in voice
    assert "State.LOADING" in window and "reveal.assistant_ready()" in window


def test_window_logs_that_the_assistant_is_ready_only_once():
    from pathlib import Path

    window = (Path(__file__).resolve().parents[1] / "friday" / "window.py").read_text(encoding="utf-8")
    assert "assistant_announced" in window
    assert window.count('logger.info("window: the assistant is ready') == 1
    assert "if not assistant_announced" in window
