"""Tests for Stage 51d-1: launcher settings persistence, API, browse and live reload."""

from __future__ import annotations

from pathlib import Path

from friday.launcher_catalog import LauncherCatalog
from friday.launcher_commands import parse_launcher_command
from friday.settings_service import SettingsService
from friday.settings_store import SettingsStore
from friday.text_input import TextInput
from friday.ui_bridge import UiBridge
from friday.ui_events import LauncherConfigChanged, UiEvent, UiEventBus
from friday.window_api import WindowApi
from friday.window_controls import WindowControls

ROOT = Path(__file__).resolve().parent.parent


class _MemStore:
    def __init__(self, saved: dict | None = None) -> None:
        self.saved = dict(saved or {})
        self.writes: list[dict] = []

    def load(self) -> dict:
        return dict(self.saved)

    def save(self, values: dict) -> None:
        self.writes.append(dict(values))


def _make(saved: dict | None = None):
    bus = UiEventBus()
    events: list[UiEvent] = []
    bus.subscribe(events.append)
    store = _MemStore(saved)
    service = SettingsService(bus, store, {})
    return service, bus, events, store


def test_store_roundtrips_launcher_config_and_drops_invalid(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    store = SettingsStore(path)
    payload = {
        "theme": "black",
        "launcher_targets": {
            "Почта": {"url": "https://mail.yandex.ru", "aliases": ["письма"]}
        },
        "launcher_scenes": {
            "Стрим": [{"kind": "music_pause"}, {"kind": "volume_set", "percent": 40}]
        },
        "launcher_scene_aliases": {"Стрим": ["эфир"]},
    }
    store.save(payload)
    loaded = store.load()
    assert loaded["launcher_targets"] == {
        "Почта": {
            "label": "Почта",
            "url": "https://mail.yandex.ru",
            "aliases": ["письма"],
        }
    }
    assert loaded["launcher_scenes"] == payload["launcher_scenes"]
    assert loaded["launcher_scene_aliases"] == {"Стрим": ["эфир"]}

    store.save(
        {
            "theme": "black",
            "launcher_targets": {"bad": {"url": "javascript:1"}},
            "launcher_scenes": {"bad": [{"kind": "shell"}]},
            "launcher_scene_aliases": "bad",
        }
    )
    assert store.load() == {"theme": "black"}


def test_service_saves_replays_and_prunes_orphan_scene_aliases() -> None:
    service, bus, events, store = _make()
    service.publish_initial()
    assert events[-1] == LauncherConfigChanged({}, {}, {})

    assert service.set_launcher_targets(
        {"Почта": {"url": "https://mail.yandex.ru", "aliases": "письма, мейл"}}
    ) is True
    assert service.set_launcher_scenes(
        {"Стрим": [{"kind": "open", "target": "Почта"}]},
        aliases={"Стрим": ["эфир"], "Лишняя": ["нет"]},
    ) is True

    snap = service.snapshot()
    assert snap["launcher_targets"]["Почта"]["aliases"] == ["письма", "мейл"]
    assert snap["launcher_scenes"] == {"Стрим": [{"kind": "open", "target": "Почта"}]}
    assert snap["launcher_scene_aliases"] == {"Стрим": ["эфир"]}
    assert any(t["key"] == "yandex_browser" for t in snap["launcher_builtin_targets"])
    assert snap["launcher_max_scene_steps"] == 8

    # Invalid update does not overwrite stored values.
    assert service.set_launcher_targets({"Плохо": {"url": "ftp://bad"}}) is False
    assert service.set_launcher_scenes({"Плохо": [{"kind": "volume_set", "percent": 150}]}) is False
    assert service.launcher_targets()["Почта"]["url"] == "https://mail.yandex.ru"
    assert len(store.writes) == 2

    # Late subscriber receives the remembered LauncherConfigChanged event.
    late: list[UiEvent] = []
    bus.subscribe(late.append)
    assert any(
        isinstance(e, LauncherConfigChanged) and "Стрим" in e.scenes for e in late
    )


def test_window_api_forwards_launcher_settings_and_browse_exe() -> None:
    service, _, _, _ = _make()
    controls = WindowControls()
    controls.bind(
        lambda: None,
        lambda: None,
        browse_exe=lambda: r"C:\Apps\MyApp.exe",
    )
    api = WindowApi(TextInput(), controls, service)

    assert api.browse_launcher_exe() == r"C:\Apps\MyApp.exe"
    assert api.set_launcher_targets({"App": {"exe": r"C:\Apps\MyApp.exe"}}) is True
    assert api.set_launcher_scenes(
        {"Учёба": [{"kind": "open", "target": "App"}]},
        {"Учёба": ["режим учебы"]},
    ) is True
    assert service.launcher_targets()["App"]["exe"] == r"C:\Apps\MyApp.exe"
    assert service.launcher_scene_aliases() == {"Учёба": ["режим учебы"]}
    assert api.set_launcher_targets("bad") is False
    assert api.set_launcher_scenes("bad") is False

    # Missing or failing callback degrades safely to empty string.
    assert WindowApi(TextInput(), WindowControls(), service).browse_launcher_exe() == ""
    controls.bind(lambda: None, lambda: None, browse_exe=lambda: (_ for _ in ()).throw(RuntimeError("boom")))
    assert api.browse_launcher_exe() == ""


def test_ui_bridge_ignores_launcher_config_event() -> None:
    scripts: list[str] = []
    bridge = UiBridge(scripts.append)
    bridge.mark_ready()
    bridge.on_event(LauncherConfigChanged({}, {}, {}))
    assert scripts == []


def test_live_catalog_updates_via_event_and_voice_wires_live_reload() -> None:
    bus = UiEventBus()
    service = SettingsService(bus, _MemStore(), {})
    catalog = LauncherCatalog()

    def _sync(event: UiEvent) -> None:
        if isinstance(event, LauncherConfigChanged):
            catalog.reload(event.targets, event.scenes, event.scene_aliases)

    bus.subscribe(_sync)
    assert parse_launcher_command("открой почту", catalog) is None

    assert service.set_launcher_targets(
        {"Почта": {"url": "https://mail.yandex.ru", "aliases": ["мейл"]}}
    ) is True
    req = parse_launcher_command("открой почту", catalog)
    assert req is not None and req.key == "custom:почта"
    assert parse_launcher_command("открой мейл", catalog) is not None

    voice_src = (ROOT / "friday" / "voice.py").read_text(encoding="utf-8")
    assert "LauncherConfigChanged" in voice_src
    assert "launcher_catalog.reload(" in voice_src


def test_window_browse_exe_uses_pywebview_filter_format() -> None:
    window_src = (ROOT / "friday" / "window.py").read_text(encoding="utf-8")
    assert '"Executable (*.exe)"' in window_src
    assert '"All files (*.*)"' in window_src
    assert "|*.exe" not in window_src
    assert "|*.*" not in window_src

