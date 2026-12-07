"""The window takes the focus when it appears or is shown again, before the fade-in."""

from __future__ import annotations

from collections.abc import Callable

from friday.window_fade import WindowFade


class Rig:
    def __init__(self, activate: Callable[[], object] | None) -> None:
        self.events: list[object] = []
        self.jobs: list[Callable[[], None]] = []
        self.now = 0.0
        self.fade = WindowFade(
            self.events.append,
            lambda: self.events.append("show"),
            lambda: self.events.append("hide"),
            spawn=self.jobs.append,
            clock=lambda: self.now,
            sleep=self._sleep,
            activate=activate,
        )

    def _sleep(self, seconds: float) -> None:
        self.now += seconds

    def run(self) -> None:
        while self.jobs:
            self.jobs.pop(0)()


def test_appear_takes_the_focus_after_uncloaking_and_before_the_fade() -> None:
    rig = Rig(lambda: rig.events.append("focus"))
    assert rig.fade.appear(lambda: rig.events.append("uncloak") or True) is True
    assert rig.events == [0.0, "uncloak", "focus"]
    rig.run()
    assert rig.events[-1] == 1.0


def test_failed_uncloak_does_not_take_the_focus() -> None:
    rig = Rig(lambda: rig.events.append("focus"))
    assert rig.fade.appear(lambda: False) is False
    assert "focus" not in rig.events


def test_show_takes_the_focus_after_showing() -> None:
    rig = Rig(lambda: rig.events.append("focus"))
    rig.fade.show()
    rig.run()
    assert rig.events[:2] == ["show", "focus"]
    assert rig.events[-1] == 1.0


def test_a_failing_focus_does_not_stop_the_fade() -> None:
    def boom() -> None:
        raise OSError("boom")

    rig = Rig(boom)
    rig.fade.appear(lambda: True)
    rig.run()
    assert rig.events[-1] == 1.0


def test_a_refused_focus_does_not_stop_the_fade() -> None:
    rig = Rig(lambda: False)
    rig.fade.show()
    rig.run()
    assert rig.events[0] == "show"
    assert rig.events[-1] == 1.0


def test_without_a_focus_hook_nothing_changes() -> None:
    rig = Rig(None)
    rig.fade.show()
    rig.run()
    assert rig.events[0] == "show"
    assert rig.events[-1] == 1.0
