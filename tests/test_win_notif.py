"""Tests for pure Windows toast notification parsing."""

from __future__ import annotations

from friday.win_notif import build_notification, extract_toast_texts


def test_extract_toast_texts_splits_title_and_body() -> None:
    title, body = extract_toast_texts(["  Артём Волков \n", "Скинул   правки", "посмотри"])
    assert title == "Артём Волков"
    assert body == "Скинул правки · посмотри"


def test_extract_toast_texts_empty_returns_blanks() -> None:
    assert extract_toast_texts([]) == ("", "")
    assert extract_toast_texts(["   ", "\n"]) == ("", "")


def test_build_notification_normalizes_and_rejects_empty() -> None:
    assert build_notification(1, "Telegram", "Telegram.TelegramDesktop", []) is None

    item = build_notification(
        42,
        "  Telegram Desktop  ",
        " Telegram.TelegramDesktop ",
        ["Заголовок", "Текст сообщения"],
        123.5,
    )
    assert item is not None
    assert item.notif_id == 42
    assert item.app_name == "Telegram Desktop"
    assert item.aumid == "Telegram.TelegramDesktop"
    assert item.title == "Заголовок"
    assert item.body == "Текст сообщения"
    assert item.created_ts == 123.5
