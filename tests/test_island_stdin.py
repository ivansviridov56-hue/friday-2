"""Exercise the same wire reader as the Qt process without a window."""
from unittest.mock import Mock

from friday.island_stdin import read_commands


def test_commands_are_delivered_in_order_until_quit():
    from unittest.mock import call

    signals = Mock()
    read_commands(signals, ["state idle", "text SGk=", "level 4", "silent 1",
                            "quit", "state speaking"])
    assert signals.mock_calls == [
        call.state.emit("idle"), call.text.emit("Hi"), call.mic_level.emit(1.0),
        call.audio_silent.emit(True), call.quit_.emit(),
    ]


def test_invalid_commands_do_not_prevent_later_updates_or_eof():
    signals = Mock()
    read_commands(signals, ["level nan", "text /w==", "text " + "A" * 8004,
                            "chunk bad", "view matte rim light"])
    signals.mic_level.emit.assert_not_called()
    signals.text.emit.assert_not_called()
    signals.chunk.emit.assert_not_called()
    signals.view.emit.assert_called_once_with("matte", "rim", "light")
    signals.quit_.emit.assert_called_once_with()
