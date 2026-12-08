"""Model-level tests: indicator, volume and notifications never overlap."""

from __future__ import annotations

from friday.island_indicator import BUSY_COOLDOWN_S, KIND_CAPS, KIND_LANGUAGE
from friday.island_model import IslandModel
from friday.island_notif import NotifItem

STEP_S = 0.02
HORIZON_S = 15.0


class _Clock:
    """Fake monotonic clock so model.tick gets a growing `now`."""

    def __init__(self) -> None:
        self.now = 0.0

    def tick(self, model: IslandModel) -> None:
        self.now += STEP_S
        model.tick(STEP_S, self.now)


_CLOCKS: dict[int, _Clock] = {}


def _tick(model: IslandModel) -> None:
    _CLOCKS.setdefault(id(model), _Clock()).tick(model)


def _model() -> IslandModel:
    return IslandModel(lambda _t: (80.0, 18.0), 18.0)


def _item() -> NotifItem:
    return NotifItem(1, "Chat", "Title", "Body", "")


def _run(model: IslandModel, seconds: float, seen: set[str], overlaps: list[int]) -> None:
    """Tick the model, record which overlays were shown and any overlap."""
    for _ in range(round(seconds / STEP_S)):
        _tick(model)
        active = {
            "indicator": model.indicator.active,
            "volume": model.volume.active,
            "notif": model.notif.active,
        }
        shown = [name for name, on in active.items() if on]
        seen.update(shown)
        if len(shown) > 1:
            overlaps.append(len(shown))


def _trigger_all(model: IslandModel) -> None:
    model.show_indicator(KIND_LANGUAGE, "EN", True)
    model.show_volume(60, False)
    model.show_notification(_item())


def test_three_overlays_at_once_queue_without_overlap() -> None:
    model = _model()
    _trigger_all(model)
    seen: set[str] = set()
    overlaps: list[int] = []
    _run(model, HORIZON_S, seen, overlaps)
    assert overlaps == []
    assert seen == {"indicator", "volume", "notif"}


def test_busy_state_holds_all_three_then_shows_them_in_turn() -> None:
    model = _model()
    model.set_state("speaking")
    _trigger_all(model)
    seen: set[str] = set()
    overlaps: list[int] = []
    _run(model, 1.0, seen, overlaps)
    assert seen == set()

    model.set_state("idle")
    _run(model, BUSY_COOLDOWN_S - 0.3, seen, overlaps)
    assert seen == set()

    _run(model, HORIZON_S, seen, overlaps)
    assert overlaps == []
    assert seen == {"indicator", "volume", "notif"}


def test_indicator_on_screen_makes_volume_wait_its_turn() -> None:
    model = _model()
    model.show_indicator(KIND_CAPS, "CAPS ВКЛ", True)
    seen: set[str] = set()
    overlaps: list[int] = []
    _run(model, 0.5, seen, overlaps)
    assert model.indicator.active

    model.show_volume(40, False)
    _run(model, 0.3, seen, overlaps)
    assert not model.volume.active

    _run(model, HORIZON_S, seen, overlaps)
    assert overlaps == []
    assert "volume" in seen


def test_two_language_and_caps_events_while_busy_show_in_order() -> None:
    model = _model()
    model.set_state("listening")
    model.show_indicator(KIND_LANGUAGE, "EN", True)
    model.show_indicator(KIND_CAPS, "CAPS ВКЛ", True)
    model.set_state("idle")
    kinds: list[str] = []
    for _ in range(round(HORIZON_S / STEP_S)):
        _tick(model)
        if model.indicator.active and (
            not kinds or kinds[-1] != model.indicator.kind
        ):
            kinds.append(model.indicator.kind)
    assert kinds == [KIND_LANGUAGE, KIND_CAPS]
