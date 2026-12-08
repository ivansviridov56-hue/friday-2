"""Tests for silencing island music edge, eye dance and lyrics on 0/mute."""

from __future__ import annotations

from friday.island_bridge import IslandBridge
from friday.island_model import IslandModel
from friday.island_process import IslandProcess
from friday.music_spectrum import SpectrumFrame
from friday.ui_bridge import UiBridge
from friday.ui_events import SystemAudioSilentChanged, UiEvent, UiEventBus
from friday.volume_control import VolumeReading
from friday.volume_publisher import VolumePublisher
from friday.ym_audio import should_watch_silence


class _FakeController:
    def __init__(self, reading: VolumeReading | None) -> None:
        self.reading = reading

    def read(self) -> VolumeReading | None:
        return self.reading

    def set_volume(self, percent: int, muted: bool) -> bool:
        self.reading = VolumeReading(percent, muted)
        return True


def _step_model(model: IslandModel, seconds: float) -> None:
    t = 0.0
    for _ in range(int(round(seconds / 0.02))):
        t += 0.02
        model.tick(0.02, t)


def test_should_watch_silence_for_music_or_lyrics() -> None:
    assert should_watch_silence("wave", "dot", "off", "off") is False
    assert should_watch_silence("wave", "eyes", "off", "off") is False
    assert should_watch_silence("bars", "dot", "off", "off") is True
    assert should_watch_silence("wave", "eyes", "groove", "off") is True
    assert should_watch_silence("wave", "dot", "off", "one") is True
    assert should_watch_silence("wave", "eyes", "off", "two") is True


def test_publisher_watch_silence_emits_only_silence_when_slider_off() -> None:
    bus = UiEventBus()
    events: list[UiEvent] = []
    bus.subscribe(events.append)
    ctrl = _FakeController(VolumeReading(0, False))
    pub = VolumePublisher(bus, ctrl, enabled=False, watch_silence=True)

    pub.poll_once()
    assert events == [SystemAudioSilentChanged(True)]

    ctrl.reading = VolumeReading(30, False)
    pub.poll_once()
    assert events[-1] == SystemAudioSilentChanged(False)

    ctrl.reading = VolumeReading(30, True)
    pub.poll_once()
    assert events[-1] == SystemAudioSilentChanged(True)

    # Read failure is fail-open (never leaves the island stuck silent)
    ctrl.reading = None
    pub.poll_once()
    assert events[-1] == SystemAudioSilentChanged(False)
    assert len(events) == 4  # no VolumeIndicatorTriggered emitted

    # Turning off watch_silence resets silence state to False
    ctrl.reading = VolumeReading(0, True)
    pub.poll_once()
    assert events[-1] == SystemAudioSilentChanged(True)
    pub.set_watch_silence(False)
    assert events[-1] == SystemAudioSilentChanged(False)


def test_bus_remembers_silence_and_ui_bridge_ignores_it() -> None:
    bus = UiEventBus()
    bus.publish(SystemAudioSilentChanged(True))
    late: list[UiEvent] = []
    bus.subscribe(late.append)
    assert SystemAudioSilentChanged(True) in late

    scripts: list[str] = []
    ui_bridge = UiBridge(scripts.append)
    ui_bridge.mark_ready()
    ui_bridge.on_event(SystemAudioSilentChanged(True))
    assert scripts == []


def test_island_bridge_and_process_forward_silence() -> None:
    class _FakeIsland:
        def __init__(self) -> None:
            self.silents: list[bool] = []

        def set_audio_silent(self, silent: bool) -> None:
            self.silents.append(silent)

        def __getattr__(self, _name: str):
            return lambda *args, **kwargs: None

    bus = UiEventBus()
    island = _FakeIsland()
    bridge = IslandBridge(bus, island)  # type: ignore[arg-type]
    bridge.start()
    bus.publish(SystemAudioSilentChanged(True))
    bus.publish(SystemAudioSilentChanged(False))
    assert island.silents == [True, False]
    bridge.close()

    sent: list[str] = []
    proc = IslandProcess()
    proc._running = True  # type: ignore[attr-defined]
    proc._send = sent.append  # type: ignore[method-assign]
    proc.set_audio_silent(True)
    proc.set_audio_silent(False)
    assert sent == ["silent 1\n", "silent 0\n"]


def test_model_silences_edge_eye_dance_and_lyrics_but_keeps_volume_bar() -> None:
    model = IslandModel(lambda _t: (80.0, 18.0), 18.0)
    model.set_look("eyes")
    model.set_edge("bars")
    model.set_eye_music("groove")
    model.set_lyric_mode("one")
    model.set_lyrics(1, "Hello world", "Next line")
    model.set_spectrum(SpectrumFrame((0.8,) * 10, 0.8, 0.8, 0.5, True))

    _step_model(model, 0.6)
    assert model.eq_blend > 0.8
    assert model.lyrics.blend > 0.8
    assert model._groove.blend > 0.8

    # System audio goes silent (0 or mute) -> edge, groove and lyrics fade away
    model.set_audio_silent(True)
    _step_model(model, 0.8)
    assert model.eq_blend < 0.05
    assert model.lyrics.blend < 0.05
    assert model._groove.blend < 0.05

    # The volume slider itself still opens when triggered on 0/mute
    model.show_volume(0, True)
    _step_model(model, 0.3)
    assert model.volume.active
    assert model.volume.muted is True

    # Audio returns -> edge, dance and the remembered lyric line come back
    _step_model(model, 2.0)
    model.set_audio_silent(False)
    _step_model(model, 0.6)
    assert model.eq_blend > 0.8
    assert model.lyrics.blend > 0.8
    assert model._groove.blend > 0.8
