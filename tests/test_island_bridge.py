from friday.island_bridge import IslandBridge
from friday.ui_events import (
    LevelChanged,
    MessageAdded,
    State,
    StateChanged,
    UiEventBus,
    ThemeChanged,
    IslandEdgeChanged,
    EyeMusicChanged,
    EyeBassChanged,
    EyeSensitivityChanged,
    EdgeSensitivityChanged,
    IslandTransparencyChanged,
    InputIndicatorTriggered,
    WinNotificationArrived,
    IslandNotifStyleChanged,
)


class FakeIsland:
    def __init__(self) -> None:
        self.states: list[str] = []
        self.themes: list[str] = []
        self.calls: list[str] = []
        self.texts: list[str] = []
        self.clears = 0
        self.reveals: list[str] = []
        self.chunks: list[tuple[int, int, float]] = []
        self.finishes = 0
        self.edges: list[str] = []
        self.eye_musics: list[str] = []
        self.eye_basses: list[str] = []
        self.eye_sensitivities: list[int] = []
        self.edge_sensitivities: list[int] = []
        self.island_transparencies: list[int] = []
        self.mic_levels: list[float] = []
        self.glass_modes: list[str] = []
        self.veils = 0
        self.indicators: list[tuple[str, str, bool]] = []
        self.volumes: list[tuple[int, bool]] = []
        self.notifications: list[tuple[int, str, str, str, str]] = []
        self.notif_styles: list[str] = []

    def set_mic_level(self, level: float) -> None:
        self.mic_levels.append(level)

    def set_glass_mode(self, mode: str) -> None:
        self.glass_modes.append(mode)

    def set_island_view(self, view: str, edge_look: str, noise: str) -> None:
        pass

    def wallpaper_changing(self) -> None:
        self.veils += 1

    def show_indicator(self, kind: str, label: str, active: bool) -> None:
        self.indicators.append((kind, label, active))

    def show_volume(self, percent: int, muted: bool) -> None:
        self.volumes.append((percent, muted))

    def show_notification(
        self, notif_id: int, app_name: str, title: str, body: str, icon_path: str = ""
    ) -> None:
        self.notifications.append((notif_id, app_name, title, body, icon_path))

    def set_notif_style(self, style: str) -> None:
        self.notif_styles.append(style)

    def set_eye_sensitivity(self, percent: int) -> None:
        self.eye_sensitivities.append(percent)

    def set_edge_sensitivity(self, percent: int) -> None:
        self.edge_sensitivities.append(percent)

    def set_island_transparency(self, percent: int) -> None:
        self.island_transparencies.append(percent)

    def set_eye_bass(self, mode: str) -> None:
        self.eye_basses.append(mode)

    def set_eye_music(self, mode: str) -> None:
        self.eye_musics.append(mode)

    def set_edge(self, edge: str) -> None:
        self.edges.append(edge)

    def set_state(self, state: str) -> None:
        self.states.append(state)
        self.calls.append(f"state:{state}")

    def set_theme(self, theme: str) -> None:
        self.themes.append(theme)
        self.calls.append(f"theme:{theme}")

    def show_text(self, text: str) -> None:
        self.texts.append(text)

    def clear_text(self) -> None:
        self.clears += 1

    def start_reveal(self, text: str) -> None:
        self.reveals.append(text)

    def reveal_chunk(self, start: int, end: int, seconds: float) -> None:
        self.chunks.append((start, end, seconds))

    def finish_reveal(self) -> None:
        self.finishes += 1

    def set_accent(self, accent: str) -> None:
        pass

    def set_look(self, look: str) -> None:
        pass


class FakeTimer:
    def __init__(self, delay, callback) -> None:
        self.delay = delay
        self.callback = callback
        self.daemon = False
        self.started = False
        self.cancelled = False

    def start(self) -> None:
        self.started = True

    def cancel(self) -> None:
        self.cancelled = True

    def fire(self) -> None:
        if not self.cancelled:
            self.callback()


def make_with_timers():
    bus = UiEventBus()
    island = FakeIsland()
    timers: list[FakeTimer] = []

    def factory(delay, callback):
        timers.append(FakeTimer(delay, callback))
        return timers[-1]

    bridge = IslandBridge(bus, island, timer_factory=factory)
    bridge.start()
    return bus, island, bridge, timers


def test_assistant_message_shows_text():
    bus, island, _, _ = make_with_timers()
    bus.publish(MessageAdded("assistant", "Hi,   how are you?", spoken=False))
    assert island.texts == ["Hi, how are you?"]


def test_user_message_is_not_shown():
    bus, island, _, _ = make_with_timers()
    bus.publish(MessageAdded("user", "привет"))
    assert island.texts == []


def test_blank_message_is_not_shown():
    bus, island, _, _ = make_with_timers()
    bus.publish(MessageAdded("assistant", "   "))
    assert island.texts == []


def test_text_is_hidden_1_5_seconds_after_speech_ends():
    bus, island, _, timers = make_with_timers()
    bus.publish(MessageAdded("assistant", "Ответ"))
    bus.publish(StateChanged(State.SPEAKING))
    assert timers == []
    bus.publish(StateChanged(State.IDLE))
    assert len(timers) == 1 and timers[0].delay == 1.5 and timers[0].started
    timers[0].fire()
    assert island.clears == 1


def test_speaking_cancels_a_pending_hide():
    bus, island, _, timers = make_with_timers()
    bus.publish(MessageAdded("assistant", "Ответ"))
    bus.publish(StateChanged(State.IDLE))
    bus.publish(StateChanged(State.SPEAKING))
    assert timers[0].cancelled
    timers[0].fire()
    assert island.clears == 0


def test_new_message_cancels_a_pending_hide():
    bus, island, _, timers = make_with_timers()
    bus.publish(MessageAdded("assistant", "One", spoken=False))
    bus.publish(StateChanged(State.IDLE))
    bus.publish(MessageAdded("assistant", "Two", spoken=False))
    assert timers[0].cancelled
    assert island.texts == ["One", "Two"]


def test_idle_without_text_schedules_nothing():
    bus, _, _, timers = make_with_timers()
    bus.publish(StateChanged(State.IDLE))
    assert timers == []


def test_unspoken_reply_is_hidden_too():
    bus, island, _, timers = make_with_timers()
    bus.publish(StateChanged(State.THINKING))
    bus.publish(MessageAdded("assistant", "Next one.", spoken=False))
    bus.publish(StateChanged(State.IDLE))
    timers[-1].fire()
    assert island.clears == 1


def test_close_cancels_a_pending_hide():
    bus, island, bridge, timers = make_with_timers()
    bus.publish(MessageAdded("assistant", "Ответ"))
    bus.publish(StateChanged(State.IDLE))
    bridge.close()
    assert timers[0].cancelled


def make() -> tuple[UiEventBus, FakeIsland, IslandBridge]:
    bus = UiEventBus()
    island = FakeIsland()
    return bus, island, IslandBridge(bus, island)


def test_state_is_forwarded_as_text():
    bus, island, bridge = make()
    bridge.start()
    bus.publish(StateChanged(State.LISTENING))
    assert island.states == ["listening"]


def test_other_events_are_ignored():
    bus, island, bridge = make()
    bridge.start()
    bus.publish(MessageAdded("user", "привет"))
    assert island.states == []


def test_late_start_gets_the_last_state():
    bus, island, bridge = make()
    bus.publish(StateChanged(State.THINKING))
    bridge.start()
    assert island.states == ["thinking"]


def test_close_stops_forwarding():
    bus, island, bridge = make()
    bridge.start()
    bridge.close()
    bus.publish(StateChanged(State.SPEAKING))
    assert island.states == []


def test_start_twice_subscribes_once():
    bus, island, bridge = make()
    bridge.start()
    bridge.start()
    bus.publish(StateChanged(State.IDLE))
    assert island.states == ["idle"]


def test_close_without_start_is_safe():
    _, _, bridge = make()
    bridge.close()


def test_theme_is_forwarded():
    bus, island, bridge = make()
    bridge.start()
    bus.publish(ThemeChanged("windows"))
    assert island.themes == ["windows"]


def test_late_start_gets_the_theme_before_the_state():
    bus, island, bridge = make()
    bus.publish(StateChanged(State.IDLE))
    bus.publish(ThemeChanged("black"))
    bridge.start()
    assert island.calls == ["theme:black", "state:idle"]


def test_edge_is_forwarded_and_replayed_on_late_start():
    bus, island, bridge = make()
    bus.publish(IslandEdgeChanged("smooth"))
    bridge.start()
    assert island.edges == ["smooth"]
    bus.publish(IslandEdgeChanged("bars"))
    assert island.edges == ["smooth", "bars"]


def test_eye_music_is_forwarded_and_replayed_on_late_start():
    bus, island, bridge = make()
    bus.publish(EyeMusicChanged("groove"))
    bridge.start()
    assert island.eye_musics == ["groove"]
    bus.publish(EyeMusicChanged("nod"))
    assert island.eye_musics == ["groove", "nod"]


def test_eye_bass_is_forwarded_and_replayed_on_late_start():
    bus, island, bridge = make()
    bus.publish(EyeBassChanged("spring"))
    bridge.start()
    assert island.eye_basses == ["spring"]
    bus.publish(EyeBassChanged("wink"))
    assert island.eye_basses == ["spring", "wink"]


def test_sensitivities_are_forwarded_and_replayed_on_late_start():
    bus, island, bridge = make()
    bus.publish(EyeSensitivityChanged(75))
    bus.publish(EdgeSensitivityChanged(30))
    bridge.start()
    assert island.eye_sensitivities == [75]
    assert island.edge_sensitivities == [30]
    bus.publish(EyeSensitivityChanged(90))
    bus.publish(EdgeSensitivityChanged(15))
    assert island.eye_sensitivities == [75, 90]
    assert island.edge_sensitivities == [30, 15]


def test_mic_level_is_forwarded():
    bus, island, bridge = make()
    bridge.start()
    bus.publish(LevelChanged(0.42))
    bus.publish(LevelChanged(0.0))
    assert island.mic_levels == [0.42, 0.0]


def test_island_transparency_is_forwarded_and_replayed_on_late_start():
    bus, island, bridge = make()
    bus.publish(IslandTransparencyChanged(40))
    bridge.start()
    assert island.island_transparencies == [40]
    bus.publish(IslandTransparencyChanged(75))
    assert island.island_transparencies == [40, 75]


def test_input_indicator_is_forwarded_to_island() -> None:
    bus = UiEventBus()
    island = FakeIsland()
    bridge = IslandBridge(bus, island)
    bridge.start()

    bus.publish(InputIndicatorTriggered("language", "EN", True))
    bus.publish(InputIndicatorTriggered("caps", "CAPS ВКЛ", True))

    assert island.indicators == [
        ("language", "EN", True),
        ("caps", "CAPS ВКЛ", True),
    ]
    bridge.close()


def test_win_notification_is_forwarded_to_island() -> None:
    bus = UiEventBus()
    island = FakeIsland()
    bridge = IslandBridge(bus, island)
    bridge.start()

    bus.publish(WinNotificationArrived(7, "Unigram", "A!B", "Hi", "Msg", "/tmp/i.png"))

    assert island.notifications == [(7, "Unigram", "Hi", "Msg", "/tmp/i.png")]
    bridge.close()


def test_notif_style_is_forwarded_and_replayed_on_late_start() -> None:
    bus = UiEventBus()
    bus.publish(IslandNotifStyleChanged("compact"))
    island = FakeIsland()
    bridge = IslandBridge(bus, island)
    bridge.start()
    assert island.notif_styles == ["compact"]
    bus.publish(IslandNotifStyleChanged("card"))
    assert island.notif_styles == ["compact", "card"]
    bridge.close()


def test_message_added_with_island_false_does_not_print_on_island() -> None:
    bus = UiEventBus()
    island = FakeIsland()
    bridge = IslandBridge(bus, island)
    bridge.start()

    bus.publish(MessageAdded("assistant", "Громкость: 50%.", spoken=False, island=False))

    assert island.texts == []
    assert island.reveals == []
    bridge.close()
