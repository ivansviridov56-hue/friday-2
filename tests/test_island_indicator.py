"""Tests for transient keyboard layout and Caps Lock island indicators."""

from __future__ import annotations

from friday.island_indicator import (
    BUSY_COOLDOWN_S,
    CAPS_OFF_COLOR,
    CAPS_ON_COLOR,
    CAPS_TTL_S,
    CAPS_W,
    CAP_W,
    KIND_CAPS,
    KIND_LANGUAGE,
    LANGUAGE_TTL_S,
    LANGUAGE_W,
    IslandIndicator,
    format_indicator_arg,
    parse_indicator_arg,
)


def _step(
    ind: IslandIndicator,
    seconds: float,
    busy: bool = False,
    blocked: bool = False,
) -> None:
    for _ in range(round(seconds / 0.02)):
        ind.tick(0.02, busy, blocked=blocked)


def test_starts_inactive_and_keeps_base_width() -> None:
    ind = IslandIndicator()
    assert not ind.active
    assert ind.blend == 0.0
    assert ind.text_alpha == 0.0
    assert ind.body_w(CAP_W) == CAP_W
    assert ind.icon_scale == 1.0


def test_language_trigger_expands_and_collapses_after_ttl() -> None:
    ind = IslandIndicator()
    ind.trigger(KIND_LANGUAGE, "EN", True)
    _step(ind, 0.35)
    assert ind.active
    assert ind.kind == KIND_LANGUAGE
    assert ind.label == "EN"
    assert ind.blend == 1.0
    assert ind.text_alpha == 1.0
    assert ind.body_w(CAP_W) == LANGUAGE_W

    _step(ind, LANGUAGE_TTL_S + 0.35)
    assert not ind.active
    assert ind.blend == 0.0
    assert ind.body_w(CAP_W) == CAP_W


def test_caps_colors_and_width() -> None:
    ind = IslandIndicator()
    ind.trigger(KIND_CAPS, "CAPS ВКЛ", True)
    _step(ind, 0.35)
    assert ind.body_w(CAP_W) == CAPS_W
    assert ind.accent_for("#3aa6d8") == CAPS_ON_COLOR

    ind.trigger(KIND_CAPS, "CAPS ВЫКЛ", False)
    _step(ind, 0.35)
    assert ind.label == "CAPS ВЫКЛ"
    assert ind.accent_for("#3aa6d8") == CAPS_OFF_COLOR
    assert ind.accent_for("#3aa6d8") != CAPS_ON_COLOR

    _step(ind, CAPS_TTL_S + 0.35)
    assert not ind.active


def test_busy_hides_the_indicator_and_it_comes_back_after_the_pause() -> None:
    ind = IslandIndicator()
    ind.trigger(KIND_LANGUAGE, "RU", True)
    _step(ind, 0.35)
    assert ind.active

    _step(ind, 0.4, busy=True)
    assert not ind.active
    assert ind.has_pending

    # Calm again, but the 2 s pause has not passed yet
    _step(ind, BUSY_COOLDOWN_S - 0.2)
    assert not ind.active
    _step(ind, 0.5)
    assert ind.active
    assert ind.label == "RU"


def test_event_during_busy_waits_and_is_shown_once_after_pause() -> None:
    ind = IslandIndicator()
    _step(ind, 0.1, busy=True)
    ind.trigger(KIND_CAPS, "CAPS ВКЛ", True)
    _step(ind, 1.0, busy=True)
    assert not ind.active
    assert ind.has_pending

    _step(ind, BUSY_COOLDOWN_S + 0.4)
    assert ind.active
    assert ind.kind == KIND_CAPS
    assert ind.label == "CAPS ВКЛ"

    _step(ind, CAPS_TTL_S + 0.6)
    assert not ind.active
    assert not ind.has_pending
    # It is not replayed
    _step(ind, 1.0)
    assert not ind.active


def test_only_the_latest_event_of_a_kind_is_kept() -> None:
    ind = IslandIndicator()
    _step(ind, 0.1, busy=True)
    ind.trigger(KIND_LANGUAGE, "EN", True)
    ind.trigger(KIND_LANGUAGE, "RU", True)
    ind.trigger(KIND_LANGUAGE, "EN", True)
    _step(ind, BUSY_COOLDOWN_S + 0.4)
    assert ind.label == "EN"

    _step(ind, LANGUAGE_TTL_S + 0.6)
    assert not ind.active
    assert not ind.has_pending


def test_language_and_caps_waiting_are_shown_one_after_another() -> None:
    ind = IslandIndicator()
    _step(ind, 0.1, busy=True)
    ind.trigger(KIND_LANGUAGE, "EN", True)
    ind.trigger(KIND_CAPS, "CAPS ВКЛ", True)
    _step(ind, BUSY_COOLDOWN_S + 0.1)
    assert ind.kind == KIND_LANGUAGE
    assert ind.label == "EN"

    # The first one keeps its full time, then the second takes over
    _step(ind, LANGUAGE_TTL_S - 0.4)
    assert ind.label == "EN"
    _step(ind, 0.8)
    assert ind.kind == KIND_CAPS
    assert ind.label == "CAPS ВКЛ"

    _step(ind, CAPS_TTL_S + 0.6)
    assert not ind.active
    assert not ind.has_pending


def test_blocked_by_volume_or_notification_waits_without_extra_pause() -> None:
    ind = IslandIndicator()
    ind.trigger(KIND_CAPS, "CAPS ВЫКЛ", False)
    _step(ind, 1.0, blocked=True)
    assert not ind.active
    assert ind.has_pending

    _step(ind, 0.4)
    assert ind.active
    assert ind.label == "CAPS ВЫКЛ"


def test_busy_while_swapping_keeps_the_newer_event() -> None:
    ind = IslandIndicator()
    ind.trigger(KIND_CAPS, "CAPS ВКЛ", True)
    _step(ind, 0.35)
    ind.trigger(KIND_LANGUAGE, "EN", True)
    ind.tick(0.02, False)
    _step(ind, 0.4, busy=True)
    assert not ind.active

    # What was on screen comes first, the newer one right after it
    _step(ind, BUSY_COOLDOWN_S + 0.5)
    assert ind.kind == KIND_CAPS
    _step(ind, CAPS_TTL_S + 0.3)
    assert ind.kind == KIND_LANGUAGE
    assert ind.label == "EN"


def test_wire_roundtrip_and_validation() -> None:
    arg = format_indicator_arg(KIND_CAPS, "CAPS ВКЛ", True)
    assert parse_indicator_arg(arg) == (KIND_CAPS, "CAPS ВКЛ", True)

    arg_lang = format_indicator_arg(KIND_LANGUAGE, "RU", True)
    assert parse_indicator_arg(arg_lang) == (KIND_LANGUAGE, "RU", True)

    assert parse_indicator_arg("bad 1 QQ==") is None
    assert parse_indicator_arg("caps 2 QQ==") is None
    assert parse_indicator_arg("caps 1 not-base64!") is None
    assert parse_indicator_arg("only two") is None


def test_rapid_swap_crossfades_width_and_text_smoothly() -> None:
    ind = IslandIndicator()
    ind.trigger(KIND_CAPS, "CAPS ВКЛ", True)
    _step(ind, 0.35)
    w_before = ind.body_w(CAP_W)
    assert w_before == CAPS_W

    # Switch to language while Caps is still visible: should fade out first, not snap
    ind.trigger(KIND_LANGUAGE, "EN", True)
    ind.tick(0.02, False)
    assert ind.kind == KIND_CAPS
    assert ind.text_alpha < 1.0
    assert ind.body_w(CAP_W) > LANGUAGE_W

    _step(ind, 0.35)
    assert ind.kind == KIND_LANGUAGE
    assert ind.label == "EN"
    assert ind.text_alpha == 1.0
    assert abs(ind.body_w(CAP_W) - LANGUAGE_W) < 1.0
