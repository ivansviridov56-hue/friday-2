import pytest

from friday.history import ConversationHistory


def test_empty_history_returns_only_new_message() -> None:
    history = ConversationHistory()
    assert history.messages_with("привет") == [{"role": "user", "content": "привет"}]


def test_includes_previous_exchanges_in_order() -> None:
    history = ConversationHistory()
    history.add_exchange("q1", "a1")
    history.add_exchange("q2", "a2")
    assert history.messages_with("q3") == [
        {"role": "user", "content": "q1"},
        {"role": "assistant", "content": "a1"},
        {"role": "user", "content": "q2"},
        {"role": "assistant", "content": "a2"},
        {"role": "user", "content": "q3"},
    ]


def test_messages_with_does_not_modify_history() -> None:
    history = ConversationHistory()
    history.messages_with("q1")
    assert len(history) == 0


def test_oldest_exchange_dropped_when_limit_exceeded() -> None:
    history = ConversationHistory(max_exchanges=2)
    for i in range(1, 4):
        history.add_exchange(f"q{i}", f"a{i}")
    contents = [m["content"] for m in history.messages_with("new")]
    assert contents == ["q2", "a2", "q3", "a3", "new"]


def test_clear_forgets_everything() -> None:
    history = ConversationHistory()
    history.add_exchange("q", "a")
    history.clear()
    assert len(history) == 0


def test_invalid_limit_rejected() -> None:
    with pytest.raises(ValueError):
        ConversationHistory(max_exchanges=0)


def test_default_history_keeps_eight_exchanges() -> None:
    history = ConversationHistory()
    for i in range(1, 10):
        history.add_exchange(f"q{i}", f"a{i}")
    assert len(history) == 8
    contents = [m["content"] for m in history.messages_with("now")]
    assert contents[0] == "q2"


def test_char_budget_drops_oldest_but_keeps_latest_exchange() -> None:
    history = ConversationHistory(max_exchanges=8, max_chars=25)
    history.add_exchange("первый", "ответ длинный один")
    history.add_exchange("второй", "ответ два")
    contents = [m["content"] for m in history.messages_with("now")]
    assert contents == ["второй", "ответ два", "now"]


def test_invalid_char_budget_rejected() -> None:
    with pytest.raises(ValueError):
        ConversationHistory(max_chars=0)
