import json
import logging

from friday.ui_bridge import UiBridge
from friday.ui_events import (
    EdgeSensitivityChanged,
    EyeBassChanged,
    EyeMusicChanged,
    EyeSensitivityChanged,
    IslandEdgeChanged,
    IslandLookChanged,
    IslandGlassChanged,
    MessageAdded,
    State,
    StateChanged,
)


def state_js(name):
    return f"window.fridayUi.setState({json.dumps(name)})"


def message_js(role, text):
    return f"window.fridayUi.addMessage({json.dumps(role)}, {json.dumps(text)})"


def test_events_before_ready_are_queued_then_flushed_in_order():
    scripts = []
    bridge = UiBridge(scripts.append)
    bridge.on_event(StateChanged(State.THINKING))
    bridge.on_event(MessageAdded("user", "привет"))
    assert scripts == []
    bridge.mark_ready()
    assert scripts == [state_js("thinking"), message_js("user", "привет")]


def test_events_after_ready_run_immediately():
    scripts = []
    bridge = UiBridge(scripts.append)
    bridge.mark_ready()
    bridge.on_event(StateChanged(State.SPEAKING))
    assert scripts == [state_js("speaking")]


def test_text_with_quotes_and_newlines_stays_one_safe_literal():
    scripts = []
    bridge = UiBridge(scripts.append)
    bridge.mark_ready()
    text = 'Он сказал "привет"\nи ушёл</script>'
    bridge.on_event(MessageAdded("assistant", text))
    assert scripts == [message_js("assistant", text)]
    assert "\n" not in scripts[0]


def test_failing_window_does_not_raise():
    def broken(_script):
        raise RuntimeError("window closed")

    bridge = UiBridge(broken)
    bridge.mark_ready()
    bridge.on_event(StateChanged(State.IDLE))


def test_error_state_reaches_the_page():
    scripts = []
    bridge = UiBridge(scripts.append)
    bridge.mark_ready()
    bridge.on_event(StateChanged(State.ERROR))
    assert scripts == [state_js("error")]


def test_island_look_event_is_ignored_without_a_warning(caplog):
    scripts = []
    bridge = UiBridge(scripts.append)
    with caplog.at_level(logging.WARNING, logger="friday.ui_bridge"):
        bridge.on_event(IslandLookChanged("eyes"))
        bridge.mark_ready()
        bridge.on_event(IslandLookChanged("equalizer"))
    assert scripts == []
    assert caplog.records == []


def test_island_edge_event_is_ignored_without_a_warning(caplog):
    scripts = []
    bridge = UiBridge(scripts.append)
    with caplog.at_level(logging.WARNING, logger="friday.ui_bridge"):
        bridge.on_event(IslandEdgeChanged("bars"))
        bridge.mark_ready()
        bridge.on_event(IslandEdgeChanged("smooth"))
    assert scripts == []
    assert caplog.records == []


def test_eye_music_event_is_ignored_without_a_warning(caplog):
    scripts = []
    bridge = UiBridge(scripts.append)
    with caplog.at_level(logging.WARNING, logger="friday.ui_bridge"):
        bridge.on_event(EyeMusicChanged("groove"))
        bridge.mark_ready()
        bridge.on_event(EyeMusicChanged("off"))
    assert scripts == []
    assert caplog.records == []


def test_eye_bass_event_is_ignored_without_a_warning(caplog):
    scripts = []
    bridge = UiBridge(scripts.append)
    with caplog.at_level(logging.WARNING, logger="friday.ui_bridge"):
        bridge.on_event(EyeBassChanged("pulse"))
        bridge.mark_ready()
        bridge.on_event(EyeBassChanged("drop"))
    assert scripts == []
    assert caplog.records == []


def test_eye_sensitivity_event_is_ignored_without_a_warning(caplog):
    scripts = []
    bridge = UiBridge(scripts.append)
    with caplog.at_level(logging.WARNING, logger="friday.ui_bridge"):
        bridge.on_event(EyeSensitivityChanged(75))
        bridge.mark_ready()
        bridge.on_event(EyeSensitivityChanged(25))
    assert scripts == []
    assert caplog.records == []


def test_edge_sensitivity_event_is_ignored_without_a_warning(caplog):
    scripts = []
    bridge = UiBridge(scripts.append)
    with caplog.at_level(logging.WARNING, logger="friday.ui_bridge"):
        bridge.on_event(EdgeSensitivityChanged(80))
        bridge.mark_ready()
        bridge.on_event(EdgeSensitivityChanged(10))
    assert scripts == []
    assert caplog.records == []


def test_island_glass_event_is_ignored_without_a_warning(caplog):
    scripts = []
    bridge = UiBridge(scripts.append)
    with caplog.at_level(logging.WARNING, logger="friday.ui_bridge"):
        bridge.on_event(IslandGlassChanged("gloss"))
        bridge.mark_ready()
        bridge.on_event(IslandGlassChanged("mica"))
    assert scripts == []
    assert caplog.records == []


def test_track_event_sends_only_playing_state_without_title_or_warning(caplog):
    # Regression (44c-1): the window never logs or receives the title/artist from TrackChanged.
    from friday.ui_events import TrackChanged

    scripts = []
    bridge = UiBridge(scripts.append)
    bridge.mark_ready()
    with caplog.at_level(logging.WARNING, logger="friday.ui_bridge"):
        bridge.on_event(TrackChanged("Secret title", "Secret artist", True, 1.0, 200.0))
        bridge.on_event(TrackChanged("Secret title", "Secret artist", True, 6.0, 200.0))
        bridge.on_event(TrackChanged("Secret title", "Secret artist", False, 6.0, 200.0))
    assert scripts == [
        "window.fridayUi.setMusicPlaying(true)",
        "window.fridayUi.setMusicPlaying(false)",
    ]
    assert "Secret" not in "".join(scripts)
    assert caplog.records == []


def test_cover_event_sends_cover_and_track_for_tooltip():
    from friday.ui_events import CoverChanged

    scripts = []
    bridge = UiBridge(scripts.append)
    bridge.mark_ready()
    bridge.on_event(CoverChanged("data:image/png;base64,AAA", idle=False, track=("Song", "Artist")))
    assert scripts == [
        'window.fridayUi.setCover("data:image/png;base64,AAA"); window.fridayUi.setOrbTrack("Song", "Artist")'
    ]


def test_an_unknown_event_is_logged_by_type_only(caplog):
    from dataclasses import dataclass

    @dataclass(frozen=True)
    class Mystery:
        text: str

    bridge = UiBridge([].append)
    bridge.mark_ready()
    with caplog.at_level(logging.WARNING, logger="friday.ui_bridge"):
        bridge.on_event(Mystery("private words"))
    assert "Mystery" in caplog.text
    assert "private words" not in caplog.text


def test_input_indicator_event_is_ignored_without_a_warning(caplog):
    from friday.ui_events import InputIndicatorTriggered

    scripts = []
    bridge = UiBridge(scripts.append)
    bridge.mark_ready()
    with caplog.at_level(logging.WARNING, logger="friday.ui_bridge"):
        bridge.on_event(InputIndicatorTriggered("language", "EN", True))
    assert scripts == []
    assert caplog.records == []


def test_win_notification_event_is_ignored_without_a_warning(caplog):
    from friday.ui_events import WinNotificationArrived

    scripts = []
    bridge = UiBridge(scripts.append)
    bridge.mark_ready()
    with caplog.at_level(logging.WARNING, logger="friday.ui_bridge"):
        bridge.on_event(WinNotificationArrived(1, "Unigram", "A!B", "Title", "Body", ""))
    assert scripts == []
    assert caplog.records == []


def test_stage45_setting_events_are_ignored_without_a_warning(caplog):
    from friday.ui_events import (
        IslandCapsChanged,
        IslandLanguageChanged,
        IslandNotifStyleChanged,
        IslandNotificationsChanged,
    )

    scripts = []
    bridge = UiBridge(scripts.append)
    bridge.mark_ready()
    with caplog.at_level(logging.WARNING, logger="friday.ui_bridge"):
        bridge.on_event(IslandNotificationsChanged(True))
        bridge.on_event(IslandNotifStyleChanged("compact"))
        bridge.on_event(IslandLanguageChanged(True))
        bridge.on_event(IslandCapsChanged(True))
    assert scripts == []
    assert caplog.records == []


class ManualTimer:
    """Collects scheduled retries; the test runs them by hand."""

    scheduled: list = []

    def __init__(self, _interval, function, args=()):
        self._function = function
        self._args = args
        self.daemon = False

    def start(self):
        ManualTimer.scheduled.append(lambda: self._function(*self._args))


def _bridge_with_page(answers, **kwargs):
    ManualTimer.scheduled = []
    scripts = []
    replies = iter(answers)
    bridge = UiBridge(
        scripts.append, lambda: next(replies), timer_factory=ManualTimer, **kwargs
    )
    return bridge, scripts


def test_events_wait_until_the_page_answers_then_flush_in_order():
    bridge, scripts = _bridge_with_page([False, False, True])
    bridge.on_event(StateChanged(State.THINKING))
    bridge.on_event(MessageAdded("user", "привет"))
    bridge.mark_ready()  # the `loaded` event came, the page is not there yet
    assert scripts == []
    ManualTimer.scheduled.pop(0)()  # second check: still not there
    assert scripts == []
    ManualTimer.scheduled.pop(0)()  # third check: ready
    assert scripts == [state_js("thinking"), message_js("user", "привет")]
    assert ManualTimer.scheduled == []


def test_a_ready_page_flushes_at_once_without_retries():
    bridge, scripts = _bridge_with_page([True])
    bridge.on_event(StateChanged(State.IDLE))
    bridge.mark_ready()
    assert scripts == [state_js("idle")]
    assert ManualTimer.scheduled == []


def test_retries_stop_after_the_limit_and_a_new_load_starts_again(caplog):
    bridge, scripts = _bridge_with_page([False, False, False, True], max_tries=2)
    bridge.on_event(StateChanged(State.IDLE))
    with caplog.at_level(logging.WARNING):
        bridge.mark_ready()
        ManualTimer.scheduled.pop(0)()
        ManualTimer.scheduled.pop(0)()
    assert ManualTimer.scheduled == []
    assert scripts == []
    assert "still not ready" in caplog.text
    bridge.mark_ready()  # the next `loaded` event
    assert scripts == [state_js("idle")]


def test_a_failing_readiness_check_counts_as_not_ready():
    ManualTimer.scheduled = []
    scripts = []

    def broken():
        raise RuntimeError("window not created")

    bridge = UiBridge(scripts.append, broken, timer_factory=ManualTimer)
    bridge.on_event(StateChanged(State.IDLE))
    bridge.mark_ready()
    assert scripts == []
    assert len(ManualTimer.scheduled) == 1


def test_a_page_that_never_starts_is_reloaded_once_then_flushed_after_the_reload():
    ManualTimer.scheduled = []
    scripts = []
    reloads = []
    answers = iter([False] * 5 + [True])
    bridge = UiBridge(
        scripts.append,
        lambda: next(answers),
        recover=lambda: reloads.append(1),
        recover_after=3,
        timer_factory=ManualTimer,
    )
    bridge.on_event(StateChanged(State.IDLE))
    bridge.mark_ready()
    while ManualTimer.scheduled:
        ManualTimer.scheduled.pop(0)()
    assert reloads == [1]
    assert scripts == [state_js("idle")]


def test_reload_is_asked_only_once_even_if_the_page_stays_broken():
    ManualTimer.scheduled = []
    reloads = []
    bridge = UiBridge(
        lambda _s: None,
        lambda: False,
        recover=lambda: reloads.append(1),
        recover_after=1,
        max_tries=6,
        timer_factory=ManualTimer,
    )
    bridge.mark_ready()
    while ManualTimer.scheduled:
        ManualTimer.scheduled.pop(0)()
    assert reloads == [1]


def test_assistant_reply_chunk_emits_append_message_chunk():
    from friday.ui_events import AssistantReplyChunk

    scripts = []
    bridge = UiBridge(scripts.append)
    bridge.mark_ready()
    bridge.on_event(AssistantReplyChunk("Первая фраза."))
    assert scripts == ['window.fridayUi.appendMessageChunk("\\u041f\\u0435\\u0440\\u0432\\u0430\\u044f \\u0444\\u0440\\u0430\\u0437\\u0430.")'] or scripts == [
        f"window.fridayUi.appendMessageChunk({json.dumps('Первая фраза.')})"
    ]
