"""Voice assistant: hold mouse side button X2, speak, hear the answer.

The window runs on the main thread (PyWebView requires it); everything else
runs in a background thread. Closing the window stops the assistant.
"""

from __future__ import annotations

import logging
import os
import threading

from pathlib import Path

from friday.app_runtime import prepare_runtime
from friday.autostart import is_autostart_enabled, set_autostart
from friday.desktop_shortcut import install_shortcuts
from friday.single_instance import SingleInstanceGuard
from friday.tray import LOADING_TITLE, Tray
from friday.island_process import IslandProcess
from friday.island_bridge import IslandBridge
from friday.eye_groove import DEFAULT_EYE_MUSIC
from friday.island_edges import DEFAULT_EDGE
from friday.island_looks import DEFAULT_LOOK
from friday.ym_audio import YandexAudioWatcher, should_capture_audio, should_watch_silence
from friday.window_lifecycle import WindowLifecycle
from friday.wallpaper_source import FileWallpaperSource
from friday.wallpaper_watcher import WallpaperWatcher
from friday.accent_publisher import AccentPublisher
from friday.accent_source import RegistryAccentSource
from friday.input_state import InputStatePublisher, Win32InputStateSource
from friday.volume_control import Win32VolumeController
from friday.volume_keys import VolumeKeyHook, VolumeOsdSync
from friday.volume_publisher import VolumePublisher
from friday.notif_icon import NotifIconCache
from friday.notif_publisher import NotifPublisher, WinNotifSource
from friday.settings_service import SettingsService
from friday.settings_store import SettingsStore
from friday.text_input import TextInput
from friday.window_api import WindowApi
from friday.window_controls import WindowControls
from friday.wake_listener import WakeListener
from friday.wake_setup import SerializedTranscriber, WakeIndicator, env_flag
from friday.screen_capture import capture_screen
from friday.screen_handler import make_screen_handler
from friday.vision import build_vision_client, describe
from friday.wave_handler import make_wave_handler
from friday.wave_card_handler import make_wave_card_handler
from friday.wave_card_ui import build_launcher as build_wave_card_launcher
from friday.wave_mood_handler import make_wave_mood_handler
from friday.wave_mood_ui import build_launcher as build_wave_mood_launcher
from friday.wave_ui import build_launcher as build_wave_launcher
from friday.weather_client import DEFAULT_GEO_CACHE_PATH, WeatherClient
from friday.weather_handler import make_weather_handler
from friday.memory_tool import make_memory_tools
from friday.music_tool import make_music_tools
from friday.weather_tool import make_weather_tool
from friday.history import ConversationHistory
from friday.memory_prompt import with_facts
from friday.memory_handler import make_memory_handler
from friday.memory_store import MemoryStore
from friday.assistant import Assistant
from friday.audio import PygamePlayer
from friday.listening_indicator import ListeningIndicator
from friday.cover_publisher import CoverPublisher
from friday.cover_source import SmtcCoverSource
from friday.level_publisher import LevelPublisher
from friday.llm import LLMClient
from friday.lyrics_music_source import SmtcMusicSource
from friday.lyrics_switch import LyricsSwitch, build_publisher
from friday.panel_cover import PanelCoverWriter, cache_folder
from friday.track_publisher import TrackPublisher
from friday.track_memory import TrackMemory
from friday.player_control import PlayerControl
from friday.mouse_trigger import XBUTTON2, SideButtonTrigger
from friday.music import MusicController
from friday.music_handler import make_music_handler
from friday.smtc import list_sessions
from friday.persona import build_system_prompt
from friday.push_to_talk import PushToTalk
from friday.recorder import Recorder
from friday.live_stt import LiveSTT
from friday.tts import speak_text
from friday.tts_stream import speak_stream
from friday.speech_events import make_chunk_publisher
from friday.tts_choice import choose_tts
from friday.turn_log import log_turn
from friday.turn_runner import TurnRunner
from friday.ui_events import (
    EyeMusicChanged,
    IslandEdgeChanged,
    IslandLookChanged,
    LauncherConfigChanged,
    LyricsModeChanged,
    State,
    StateChanged,
    UiEvent,
    UiEventBus,
    VolumeIndicatorTriggered,
    WallpaperChanging,
)
from friday.window import run_window
from friday.music_search import TrackSearch
from friday.command_chain import build_command_chain, describe_capabilities
from friday.play_handler import make_play_handler
from friday.ym_ui import build_launcher
from friday.artist_handler import make_artist_handler
from friday.windows_actions import Win32WindowsActions
from friday.windows_handler import make_windows_handler
from friday.windows_tool import make_windows_tool
from friday.launcher_actions import Win32LauncherActions
from friday.launcher_catalog import LauncherCatalog
from friday.launcher_handler import make_launcher_handler
from friday.launcher_tool import make_launcher_tool
from friday.artist_search import ArtistSearch
from friday.ym_artist_ui import build_artist_launcher

log = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MEMORY_FILE = PROJECT_ROOT / "data" / "memory" / "facts.json"


def _start_assistant(
    bus: UiEventBus,
    stop: threading.Event,
    text_input: TextInput,
    settings: SettingsService | None = None,
) -> None:
    """Background thread: load models, wire everything, wait until `stop`."""
    trigger = None
    listener = None
    recorder = None
    level_publisher = None
    cover_publisher = None
    on_launcher_config = None
    stt = None
    try:
        bus.publish(StateChanged(State.LOADING))
        tts_choice = choose_tts(os.environ.get("TTS_ENGINE"))

        def _warm_up_voice() -> None:
            try:
                tts_choice.warm_up()
            except Exception:
                log.exception("voice warm-up failed")

        voice_warm = threading.Thread(target=_warm_up_voice, name="tts-warm-up", daemon=True)
        voice_warm.start()
        stt = LiveSTT(os.environ.get("STT_ENGINE"), stop)
        log.info("Прогреваю распознавание речи...")
        def speech_sample(text: str) -> bytes:
            voice_warm.join(timeout=2)
            if voice_warm.is_alive() or stop.is_set():
                raise TimeoutError("Voice still loading")
            return tts_choice.engine(text)

        stt.warm_up(speech_sample if tts_choice.engine is not None else None)
        if stop.is_set():
            return
        shared_stt = SerializedTranscriber(stt)

        player = PygamePlayer()

        publish_chunk = make_chunk_publisher(bus)

        def speak(text: str) -> None:
            speak_text(
                text,
                player.play,
                engine=tts_choice.engine,
                on_chunk=publish_chunk,
            )

        def speak_sentences(chunks) -> None:
            speak_stream(
                chunks,
                player.play,
                engine=tts_choice.engine,
                on_chunk=publish_chunk,
            )

        vision_client = build_vision_client()
        token = os.environ.get("YM_TOKEN")
        memory = MemoryStore(MEMORY_FILE)
        history = ConversationHistory()
        saved_cities = settings.weather_cities if settings is not None else (lambda: ())
        aliases = settings.weather_aliases if settings is not None else (lambda: {})
        weather_client = WeatherClient(geo_cache_path=DEFAULT_GEO_CACHE_PATH)
        weather_tool = make_weather_tool(
            weather_client,
            saved_cities=saved_cities,
            aliases=aliases,
        )
        wave_mood_launcher = build_wave_mood_launcher()
        wave_card_launcher = build_wave_card_launcher()
        wave_launcher = build_wave_launcher()
        track_search = TrackSearch(token)
        track_launcher = build_launcher()
        artist_search = ArtistSearch(token)
        artist_launcher = build_artist_launcher()
        music_controller = MusicController(list_sessions)

        memory_tools = make_memory_tools(memory, on_forgotten=history.clear)
        music_tools = make_music_tools(
            controller=music_controller,
            track_search=track_search,
            track_launcher=track_launcher,
            artist_search=artist_search,
            artist_launcher=artist_launcher,
            wave_launcher=wave_launcher,
            mood_launcher=wave_mood_launcher,
            card_launcher=wave_card_launcher,
        )

        windows_actions = Win32WindowsActions(
            Win32VolumeController(),
            on_volume_changed=lambda pct, muted: bus.publish(
                VolumeIndicatorTriggered(pct, muted)
            ),
        )
        windows_tool = make_windows_tool(windows_actions)
        launcher_catalog = LauncherCatalog(
            settings.launcher_targets() if settings is not None else None,
            settings.launcher_scenes() if settings is not None else None,
            settings.launcher_scene_aliases() if settings is not None else None,
        )

        def _sync_launcher_config(event: UiEvent) -> None:
            if isinstance(event, LauncherConfigChanged):
                launcher_catalog.reload(event.targets, event.scenes, event.scene_aliases)

        on_launcher_config = _sync_launcher_config
        bus.subscribe(on_launcher_config)
        launcher_actions = Win32LauncherActions(
            launcher_catalog,
            windows=windows_actions,
            music=music_controller,
        )
        launcher_tool = make_launcher_tool(launcher_actions, launcher_catalog)
        handlers = {
            "memory": make_memory_handler(memory, on_forgotten=history.clear),
            "screen": make_screen_handler(
                capture_screen,
                lambda shot, question: describe(vision_client, shot, question),
                announce=speak,
            ),
            "weather": make_weather_handler(
                weather_client,
                saved_cities=saved_cities,
                aliases=aliases,
            ),
            "wave_mood": make_wave_mood_handler(wave_mood_launcher),
            "wave_card": make_wave_card_handler(wave_card_launcher),
            "wave": make_wave_handler(wave_launcher),
            "play": make_play_handler(track_search, track_launcher),
            "artist": make_artist_handler(artist_search, artist_launcher),
            "windows": make_windows_handler(windows_actions),
            "launcher": make_launcher_handler(launcher_actions, launcher_catalog),
            "music": make_music_handler(music_controller),
        }
        capabilities = describe_capabilities(handlers.keys())
        assistant = Assistant(
            shared_stt,
            LLMClient(),
            speak,
            speak_stream=speak_sentences,
            system_prompt=lambda: with_facts(
                build_system_prompt(
                    capabilities=capabilities,
                    saved_cities=saved_cities(),
                    custom_launcher_hint=launcher_catalog.format_custom_prompt(),
                ),
                memory.facts(),
            ),
            events=bus,
            history=history,
            commands=build_command_chain(handlers),
            tools=(weather_tool, *memory_tools, *music_tools, windows_tool, launcher_tool),
        )

        def run_turn(item) -> None:
            if isinstance(
                item, str
            ):  # a phrase already recognized by the wake listener
                log_turn(assistant.handle_text(item))
            else:
                log_turn(assistant.handle_audio(item))

        runner = TurnRunner(run_turn)
        text_input.set_handler(runner.submit)
        indicator = ListeningIndicator(bus, lambda: runner.is_busy)

        def submit(audio) -> bool:
            accepted = runner.submit(audio)
            indicator.on_audio_submitted(accepted)
            return accepted

        def release() -> None:
            ptt.release()
            indicator.on_release()

        recorder = Recorder()
        recorder.open()
        level_publisher = LevelPublisher(bus, recorder)
        level_publisher.start()
        cover_publisher = CoverPublisher(bus, SmtcCoverSource())
        bus.subscribe(cover_publisher.on_event)
        cover_publisher.start()
        ptt = PushToTalk(recorder, submit)
        if env_flag(os.environ.get("WAKE_WORD")):
            wake_indicator = WakeIndicator(bus)
            listener = WakeListener(
                recorder,
                shared_stt,
                runner.submit,
                lambda: runner.is_busy or recorder.is_recording,
                on_event=wake_indicator.on_event,
                log_text=env_flag(os.environ.get("WAKE_DEBUG")),
            )
            listener.start()
            log.info('Слово-активатор включено: скажи "Пятница, ..."')

        def press() -> None:
            indicator.on_press()
            ptt.press()

        trigger = SideButtonTrigger(XBUTTON2, press, release)
        trigger.start()
        bus.publish(StateChanged(State.IDLE))
        log.info(
            "Пятница готова. Зажми боковую кнопку мыши X2 и говори. Закрой окно: выход."
        )
        while not stop.wait(0.5):
            pass
    except Exception:
        log.exception("assistant crashed")
        bus.publish(StateChanged(State.ERROR))
    finally:
        text_input.set_handler(None)
        if stt is not None:
            stt.close()
        if on_launcher_config is not None:
            bus.unsubscribe(on_launcher_config)
        if listener is not None:
            listener.stop()
        if trigger is not None:
            trigger.stop()
        if level_publisher is not None:
            level_publisher.close()
        if cover_publisher is not None:
            bus.unsubscribe(cover_publisher.on_event)
            cover_publisher.close()
        if recorder is not None:
            recorder.close()


def main() -> None:
    prepare_runtime(PROJECT_ROOT)
    guard = SingleInstanceGuard()
    if not guard.acquire():
        guard.notify_existing()
        log.info("another Friday instance is active, bringing window to front")
        return

    bus = UiEventBus()
    settings = SettingsService(bus, SettingsStore(), os.environ)
    settings.publish_initial()
    accent_publisher = AccentPublisher(bus, RegistryAccentSource())
    accent_publisher.start()
    wallpaper_watcher = WallpaperWatcher(
        FileWallpaperSource(), lambda: bus.publish(WallpaperChanging())
    )
    wallpaper_watcher.start()
    input_publisher = InputStatePublisher(
        bus, Win32InputStateSource(), language_enabled=False, caps_enabled=False
    )
    bus.subscribe(input_publisher.on_event)
    input_publisher.start()
    volume_publisher = VolumePublisher(bus, Win32VolumeController(), enabled=False)
    volume_hook = VolumeKeyHook(
        volume_publisher.enqueue, suppress=False, can_handle=lambda: volume_publisher.healthy
    )
    volume_osd_sync = VolumeOsdSync(volume_hook)
    bus.subscribe(volume_publisher.on_event)
    bus.subscribe(volume_osd_sync.on_event)
    volume_publisher.start()
    stop = threading.Event()
    text_input = TextInput()
    controls = WindowControls()
    lifecycle = WindowLifecycle()
    tray = Tray(lifecycle.show, lifecycle.quit, title=LOADING_TITLE)
    tray.start()
    guard.start_listener(lifecycle.show)

    def _sync_tray_status(event: UiEvent) -> None:
        if isinstance(event, StateChanged) and event.state in (State.IDLE, State.ERROR):
            tray.set_loading(False)

    bus.subscribe(_sync_tray_status)
    island = IslandProcess()
    island_bridge = None
    ym_audio = None
    lyrics = None
    track_publisher = None
    player = None
    panel_cover = None
    notif_publisher = None
    on_edge = None
    if island.start():
        island_bridge = IslandBridge(bus, island)
        island_bridge.start()
        lyrics = LyricsSwitch(
            bus, lambda: build_publisher(bus, os.environ.get("YM_TOKEN"))
        )
        lyrics.start()
        track_publisher = TrackPublisher(
            bus,
            SmtcMusicSource(),
            memory=TrackMemory(PROJECT_ROOT / "data" / "last_track.json"),
        )
        track_publisher.start()
        player = PlayerControl(MusicController(list_sessions), track_publisher.refresh)
        player.start()
        island.set_button_handler(player.press)
        island.set_seek_handler(player.seek)
        panel_cover = PanelCoverWriter(
            island.set_cover,
            cache_folder(PROJECT_ROOT),
            keep=PROJECT_ROOT / "data" / "last_cover.png",
        )
        panel_cover.restore()
        bus.subscribe(panel_cover.on_event)
        notif_publisher = NotifPublisher(
            bus,
            WinNotifSource(),
            NotifIconCache(cache_folder(PROJECT_ROOT)),
            enabled=False,
        )
        bus.subscribe(notif_publisher.on_event)
        island.set_notif_handler(notif_publisher.handle_action)
        notif_publisher.start()
        watcher = YandexAudioWatcher(island.set_spectrum)
        watcher.start()
        ym_audio = watcher
        audio_lock = threading.Lock()
        audio_state = {
            "edge": DEFAULT_EDGE,
            "look": DEFAULT_LOOK,
            "eye_music": DEFAULT_EYE_MUSIC,
            "lyric_mode": "off",
        }

        def _sync_audio(event: UiEvent) -> None:
            with audio_lock:
                if isinstance(event, IslandEdgeChanged):
                    audio_state["edge"] = event.name
                elif isinstance(event, IslandLookChanged):
                    audio_state["look"] = event.name
                elif isinstance(event, EyeMusicChanged):
                    audio_state["eye_music"] = event.name
                elif isinstance(event, LyricsModeChanged):
                    audio_state["lyric_mode"] = event.mode
                else:
                    return
                enabled = should_capture_audio(
                    audio_state["edge"],
                    audio_state["look"],
                    audio_state["eye_music"],
                )
                watch_silence = should_watch_silence(
                    audio_state["edge"],
                    audio_state["look"],
                    audio_state["eye_music"],
                    audio_state["lyric_mode"],
                )
            watcher.set_enabled(enabled)
            volume_publisher.set_watch_silence(watch_silence)

        on_edge = _sync_audio
        bus.subscribe(on_edge)
    else:
        log.warning("island is not available, continuing without it")
    worker = threading.Thread(
        target=_start_assistant,
        args=(bus, stop, text_input, settings),
        name="assistant",
        daemon=True,
    )
    worker.start()
    try:
        run_window(
            bus,
            WindowApi(
                text_input,
                controls,
                settings,
                music_toggle=lambda: player.press("toggle") if player else None,
                autostart_reader=is_autostart_enabled,
                autostart_writer=lambda enabled: set_autostart(enabled, PROJECT_ROOT),
                shortcut_installer=lambda: install_shortcuts(PROJECT_ROOT),
            ),
            controls,
            lifecycle,
            wait_for_assistant=True,
        )  # blocks until the tray "Выйти"
    finally:
        bus.unsubscribe(_sync_tray_status)
        if on_edge is not None:
            bus.unsubscribe(on_edge)
        if ym_audio is not None:
            ym_audio.close()
        if lyrics is not None:
            lyrics.close()
        if player is not None:
            player.close()
        if track_publisher is not None:
            track_publisher.close()
        if notif_publisher is not None:
            bus.unsubscribe(notif_publisher.on_event)
            notif_publisher.close()
        if panel_cover is not None:
            bus.unsubscribe(panel_cover.on_event)
            panel_cover.close()
        if island_bridge is not None:
            island_bridge.close()
        island.stop()
        tray.close()
        guard.close()
        stop.set()
        volume_hook.stop()
        bus.unsubscribe(volume_osd_sync.on_event)
        bus.unsubscribe(volume_publisher.on_event)
        volume_publisher.close()
        bus.unsubscribe(input_publisher.on_event)
        input_publisher.close()
        accent_publisher.close()
        wallpaper_watcher.close()
        if worker.is_alive():
            worker.join(timeout=5)


if __name__ == "__main__":
    main()
