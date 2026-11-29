from pathlib import Path

JS = (Path(__file__).resolve().parent.parent / "friday" / "ui" / "app.js").read_text(
    encoding="utf-8"
)


def test_chat_scroll_duration_is_a_named_constant():
    assert "const CHAT_SCROLL_MS" in JS


def test_chat_scrolls_through_own_animation():
    assert "function scrollChatToBottom" in JS
    assert "scrollChatToBottom();" in JS


def test_chat_has_no_instant_scroll_jump():
    assert "chat.scrollTop = chat.scrollHeight" not in JS
