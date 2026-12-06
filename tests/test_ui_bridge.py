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


def test_track_event_is_ignored_without_a_warning(caplog):
    # Regression (44c-1): the window logged a warning with the title and the artist.
    from friday.ui_events import TrackChanged

    scripts = []
    bridge = UiBridge(scripts.append)
    bridge.mark_ready()
    with caplog.at_level(logging.WARNING, logger="friday.ui_bridge"):
        bridge.on_event(TrackChanged("Secret title", "Secret artist", True, 1.0, 200.0))
    assert scripts == []
    assert caplog.records == []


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
