"""Tests for island Windows notification queue, busy delay, slide swaps, and clicks."""

from __future__ import annotations

from friday.island_notif import (
    CAP_H,
    CAP_W,
    ACTION_DISMISS,
    ACTION_OPEN,
    BUSY_COOLDOWN_S,
    CARD_H,
    CARD_W,
    COMPACT_H,
    COMPACT_W,
    NOTIF_TTL_S,
    OPEN_S,
    SLIDE_PX,
    SLIDE_S,
    IslandNotif,
    NotifItem,
    format_notif_action_line,
    format_notif_arg,
    parse_notif_action_line,
    parse_notif_arg,
    style_or_default,
)


def _step(notif: IslandNotif, seconds: float, busy: bool = False, blocked: bool = False) -> None:
    steps = max(1, round(seconds / 0.02))
    dt = seconds / steps
    for _ in range(steps):
        notif.tick(dt, busy, blocked=blocked)


def _item(nid: int, app: str = "Unigram", title: str = "Иван", body: str = "Привет") -> NotifItem:
    return NotifItem(notif_id=nid, app_name=app, title=title, body=body, icon_path="")


def test_style_and_wire_roundtrip() -> None:
    assert style_or_default("compact") == "compact"
    assert style_or_default("unknown") == "card"

    item = NotifItem(45425, "Unigram", "Чат", "Текст — эмодзи 🙂", "C:/cache/notif_icon_a.png")
    arg = format_notif_arg(item)
    assert parse_notif_arg(arg) == item

    item_no_body = NotifItem(10, "Windows", "Снимок", "", "")
    assert parse_notif_arg(format_notif_arg(item_no_body)) == item_no_body

    assert parse_notif_arg("bad") is None
    assert parse_notif_arg("-1 QQ== QQ== - -") is None
    assert parse_notif_arg("10 not_b64 QQ== - -") is None
    assert parse_notif_arg("10 QQ== - - -") is None  # empty title and body

    assert parse_notif_action_line(format_notif_action_line(ACTION_OPEN, 45425)) == (
        ACTION_OPEN,
        45425,
    )
    assert parse_notif_action_line(format_notif_action_line(ACTION_DISMISS, 99)) == (
        ACTION_DISMISS,
        99,
    )
    assert parse_notif_action_line("notif bad 1") is None
    assert parse_notif_action_line("panel button toggle") is None


def test_push_shows_immediately_when_calm_and_supports_card_and_compact() -> None:
    notif = IslandNotif()
    notif.push(_item(1))
    _step(notif, OPEN_S + 0.04)
    assert notif.active
    assert notif.current == _item(1)
    assert notif.blend == 1.0
    assert notif.content_alpha == 1.0
    assert notif.body_w(CAP_W) == CARD_W
    assert notif.body_h(CAP_H) == CARD_H

    _step(notif, NOTIF_TTL_S + 0.35)
    assert not notif.active
    assert notif.body_w(CAP_W) == CAP_W
    assert notif.body_h(CAP_H) == CAP_H

    notif.set_style("compact")
    notif.push(_item(2))
    _step(notif, OPEN_S + 0.04)
    assert notif.body_w(CAP_W) == COMPACT_W
    assert notif.body_h(CAP_H) == COMPACT_H


def test_busy_defers_and_waits_two_seconds_after_returning_to_idle() -> None:
    notif = IslandNotif()
    notif.push(_item(10))
    _step(notif, 1.0, busy=True)
    assert not notif.active
    assert notif.queue_count == 1

    # Leaving busy: waits BUSY_COOLDOWN_S (2.0s) before showing.
    _step(notif, BUSY_COOLDOWN_S - 0.15, busy=False)
    assert notif.current is None
    assert notif.queue_count == 1

    _step(notif, 0.25 + OPEN_S, busy=False)
    assert notif.current == _item(10)
    assert notif.blend == 1.0


def test_busy_interruption_requeues_active_notification() -> None:
    notif = IslandNotif()
    notif.push(_item(1))
    _step(notif, OPEN_S + 0.04)
    assert notif.current == _item(1)

    # Friday starts speaking or panel opens -> hides and puts notification back in queue
    _step(notif, 0.35, busy=True)
    assert not notif.active
    assert notif.queue_count == 1

    _step(notif, BUSY_COOLDOWN_S + OPEN_S + 0.1, busy=False)
    assert notif.current == _item(1)


def test_queued_notifications_slide_smoothly_up_and_in_from_below() -> None:
    notif = IslandNotif()
    notif.push(_item(1, title="First"))
    notif.push(_item(2, title="Second"))
    _step(notif, OPEN_S + 0.04)
    assert notif.current and notif.current.notif_id == 1
    assert notif.queue_count == 1

    # Let TTL expire so #1 slides up and #2 slides up from below
    _step(notif, NOTIF_TTL_S + 0.02)
    assert notif.current and notif.current.notif_id == 2
    assert notif.outgoing and notif.outgoing.notif_id == 1
    assert 0.0 < notif.slide_blend < 1.0
    assert -SLIDE_PX < notif.outgoing_y_offset < 0.0
    assert 0.0 < notif.current_y_offset < SLIDE_PX

    _step(notif, SLIDE_S)
    assert notif.outgoing is None
    assert notif.current_y_offset == 0.0
    assert notif.current_alpha == 1.0


def test_hover_pauses_ttl_and_clicks_trigger_open_or_dismiss() -> None:
    notif = IslandNotif()
    notif.push(_item(55))
    notif.push(_item(56))
    _step(notif, OPEN_S + 0.04)

    # Hover over notification body -> TTL must not expire
    notif.point(120.0, 30.0)
    assert notif.hovering
    assert not notif.close_hover
    _step(notif, NOTIF_TTL_S + 2.0)
    assert notif.current and notif.current.notif_id == 55

    # Click body -> returns ("open", 55) and advances queue to #56
    assert notif.press(True) is None
    assert notif.pressed
    assert notif.press(False) == (ACTION_OPEN, 55)
    assert notif.current and notif.current.notif_id == 56

    _step(notif, SLIDE_S)
    # Hover top-right close corner and click -> returns ("dismiss", 56)
    notif.point(CARD_W - 10.0, 10.0)
    assert notif.close_hover
    assert notif.press(True) is None
    assert notif.press(False) == (ACTION_DISMISS, 56)
    assert notif.current is None
