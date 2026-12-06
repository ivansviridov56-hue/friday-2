"""Tests for Windows keyboard layout decoding and InputStatePublisher."""

from __future__ import annotations

from friday.input_state import InputStatePublisher, lang_code_from_hkl
from friday.island_indicator import KIND_CAPS, KIND_LANGUAGE
from friday.ui_events import (
    InputIndicatorTriggered,
    IslandCapsChanged,
    IslandLanguageChanged,
    UiEvent,
    UiEventBus,
)


class FakeInputSource:
    def __init__(self, reading: tuple[str, bool] | None) -> None:
        self.reading = reading

    def read(self) -> tuple[str, bool] | None:
        return self.reading


def test_lang_code_from_hkl_decodes_common_layouts() -> None:
    assert lang_code_from_hkl(0x04190419) == "RU"
    assert lang_code_from_hkl(0x04090409) == "EN"
    assert lang_code_from_hkl(0x08090809) == "EN"
    assert lang_code_from_hkl(0x04220422) == "UK"
    assert lang_code_from_hkl(0x04070407) == "DE"
    assert lang_code_from_hkl(0) == ""


def test_first_poll_sets_baseline_without_publishing() -> None:
    bus = UiEventBus()
    seen: list[UiEvent] = []
    bus.subscribe(seen.append)
    src = FakeInputSource(("RU", False))
    pub = InputStatePublisher(bus, src)

    pub.poll_once()
    assert seen == []

    src.reading = ("EN", False)
    pub.poll_once()
    assert seen == [InputIndicatorTriggered(KIND_LANGUAGE, "EN", True)]


def test_caps_lock_toggle_publishes_on_and_off() -> None:
    bus = UiEventBus()
    seen: list[UiEvent] = []
    bus.subscribe(seen.append)
    src = FakeInputSource(("RU", False))
    pub = InputStatePublisher(bus, src)

    pub.poll_once()
    src.reading = ("RU", True)
    pub.poll_once()
    src.reading = ("RU", False)
    pub.poll_once()

    assert seen == [
        InputIndicatorTriggered(KIND_CAPS, "CAPS ВКЛ", True),
        InputIndicatorTriggered(KIND_CAPS, "CAPS ВЫКЛ", False),
    ]


def test_disabled_toggles_suppress_corresponding_events() -> None:
    bus = UiEventBus()
    seen: list[UiEvent] = []
    bus.subscribe(seen.append)
    src = FakeInputSource(("RU", False))
    pub = InputStatePublisher(bus, src, language_enabled=False, caps_enabled=False)

    pub.poll_once()
    src.reading = ("EN", True)
    pub.poll_once()
    assert seen == []

    pub.set_enabled(language=True, caps=True)
    src.reading = ("RU", False)
    pub.poll_once()
    assert len(seen) == 2


def test_empty_layout_reading_does_not_flicker() -> None:
    bus = UiEventBus()
    seen: list[UiEvent] = []
    bus.subscribe(seen.append)
    src = FakeInputSource(("RU", False))
    pub = InputStatePublisher(bus, src)

    pub.poll_once()
    src.reading = ("", False)
    pub.poll_once()
    src.reading = ("RU", False)
    pub.poll_once()
    assert seen == []


def test_on_event_toggles_language_and_caps_independently() -> None:
    bus = UiEventBus()
    seen: list[UiEvent] = []
    bus.subscribe(seen.append)
    src = FakeInputSource(("RU", False))
    pub = InputStatePublisher(bus, src, language_enabled=False, caps_enabled=False)
    pub.poll_once()
    pub.on_event(IslandLanguageChanged(True))
    src.reading = ("EN", True)
    pub.poll_once()
    assert seen == [InputIndicatorTriggered(KIND_LANGUAGE, "EN", True)]
    pub.on_event(IslandCapsChanged(True))
    src.reading = ("EN", False)
    pub.poll_once()
    assert seen[-1] == InputIndicatorTriggered(KIND_CAPS, "CAPS ВЫКЛ", False)
