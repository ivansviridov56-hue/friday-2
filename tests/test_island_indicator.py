"""Tests for transient keyboard layout and Caps Lock island indicators."""

from __future__ import annotations

from friday.island_indicator import (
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


def _step(ind: IslandIndicator, seconds: float, allowed: bool = True) -> None:
    for _ in range(int(seconds / 0.02)):
        ind.tick(0.02, allowed)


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


def test_disallowed_cancels_and_prevents_stale_replay() -> None:
    ind = IslandIndicator()
    ind.trigger(KIND_LANGUAGE, "RU", True)
    _step(ind, 0.35)
    assert ind.active

    _step(ind, 0.4, allowed=False)
    assert not ind.active
    # Becoming allowed again does not resurrect the old indicator
    _step(ind, 0.2, allowed=True)
    assert not ind.active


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
    ind.tick(0.02, True)
    assert ind.kind == KIND_CAPS
    assert ind.text_alpha < 1.0
    assert ind.body_w(CAP_W) > LANGUAGE_W

    _step(ind, 0.35)
    assert ind.kind == KIND_LANGUAGE
    assert ind.label == "EN"
    assert ind.text_alpha == 1.0
    assert abs(ind.body_w(CAP_W) - LANGUAGE_W) < 1.0
