from __future__ import annotations

from friday.chat import build_chat_messages
from friday.history import ConversationHistory


def test_build_chat_messages_uses_fresh_text_mode_prompt_and_history() -> None:
    history = ConversationHistory()
    history.add_exchange("привет", "привет, босс")
    messages = build_chat_messages(history, "как дела?")
    assert messages[0]["role"] == "system"
    assert "Сейчас:" in messages[0]["content"]
    assert "смотреть на экран" not in messages[0]["content"]
    assert messages[1:] == [
        {"role": "user", "content": "привет"},
        {"role": "assistant", "content": "привет, босс"},
        {"role": "user", "content": "как дела?"},
    ]
