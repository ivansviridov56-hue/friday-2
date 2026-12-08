"""Tests for transient island volume slider indicator and busy cooldown."""

from __future__ import annotations

from pathlib import Path

from friday.island_bridge import IslandBridge
from friday.island_model import CAP_W, IslandModel
from friday.island_process import IslandProcess
from friday.island_volume import (
    BUSY_COOLDOWN_S,
    MUTED_COLOR,
    VOLUME_TTL_S,
    VOLUME_W,
    IslandVolume,
    format_volume_arg,
    parse_volume_arg,
)
from friday.ui_events import UiEventBus, VolumeIndicatorTriggered

ROOT = Path(__file__).resolve().parent.parent


def _step(
    vol: IslandVolume,
    seconds: float,
    *,
    busy: bool = False,
    blocked: bool = False,
) -> None:
    for _ in range(int(round(seconds / 0.02))):
        vol.tick(0.02, busy, blocked=blocked)


def _step_model(model: IslandModel, seconds: float) -> None:
    t = 0.0
    for _ in range(int(round(seconds / 0.02))):
        t += 0.02
        model.tick(0.02, t)


def test_starts_inactive_and_keeps_base_width() -> None:
    vol = IslandVolume()
    assert not vol.active
    assert not vol.wanted
    assert not vol.has_pending
    assert vol.blend == 0.0
    assert vol.content_alpha == 0.0
    assert vol.body_w(CAP_W) == CAP_W
    assert vol.icon_scale == 1.0


def test_trigger_calm_expands_and_collapses_after_ttl() -> None:
    vol = IslandVolume()
    vol.trigger(64, False)
    _step(vol, 0.30)
    assert vol.active
    assert vol.wanted
    assert vol.blend == 1.0
    assert vol.content_alpha == 1.0
    assert vol.percent == 64
    assert vol.label == "64"
    assert abs(vol.level - 0.64) < 0.01
    assert vol.body_w(CAP_W) == VOLUME_W
    assert vol.icon_scale < 1.0

    _step(vol, VOLUME_TTL_S + 0.35)
    assert not vol.active
    assert vol.blend == 0.0
    assert vol.body_w(CAP_W) == CAP_W


def test_rapid_steps_animate_level_and_extend_ttl() -> None:
    vol = IslandVolume()
    vol.trigger(40, False)
    _step(vol, 0.30)
    _step(vol, 1.0)
    assert vol.wanted
    vol.trigger(70, False)
    _step(vol, 0.02)
    assert 0.40 < vol.level < 0.70
    _step(vol, 0.60)
    assert vol.wanted
    assert abs(vol.level - 0.70) < 0.01


def test_accent_uses_state_color_and_dims_when_muted() -> None:
    vol = IslandVolume()
    vol.trigger(50, False)
    _step(vol, 0.30)
    assert vol.accent_for("#3aa6d8") == "#3aa6d8"

    vol.trigger(50, True)
    _step(vol, 0.25)
    assert vol.muted is True
    assert vol.label == "50"
    assert vol.accent_for("#3aa6d8") == MUTED_COLOR


def test_busy_defers_latest_volume_until_calm_cooldown() -> None:
    vol = IslandVolume()
    _step(vol, 0.1, busy=True)
    vol.trigger(20, False)
    vol.trigger(48, False)
    _step(vol, 0.4, busy=True)
    assert not vol.active
    assert vol.has_pending

    # Still within 2.0 s cooldown after returning to idle
    _step(vol, BUSY_COOLDOWN_S - 0.2, busy=False)
    assert not vol.active
    assert vol.has_pending

    # Cooldown expires -> shows latest volume (48%)
    _step(vol, 0.4, busy=False)
    assert vol.active
    assert vol.percent == 48
    assert vol.label == "48"
    assert not vol.has_pending


def test_active_volume_hides_on_busy_and_reappears_after_cooldown() -> None:
    vol = IslandVolume()
    vol.trigger(55, False)
    _step(vol, 0.30, busy=False)
    assert vol.active

    _step(vol, 0.40, busy=True)
    assert not vol.active
    assert vol.has_pending

    _step(vol, BUSY_COOLDOWN_S + 0.30, busy=False)
    assert vol.active
    assert vol.percent == 55


def test_blocked_waits_without_resetting_cooldown() -> None:
    vol = IslandVolume()
    vol.trigger(32, False)
    _step(vol, 0.5, busy=False, blocked=True)
    assert not vol.active
    assert vol.has_pending

    _step(vol, 0.25, busy=False, blocked=False)
    assert vol.active
    assert vol.percent == 32


def test_wire_roundtrip_and_validation() -> None:
    assert format_volume_arg(42, False) == "42 0"
    assert format_volume_arg(120, True) == "100 1"
    assert parse_volume_arg("42 0") == (42, False)
    assert parse_volume_arg("0 1") == (0, True)
    assert parse_volume_arg("101 0") is None
    assert parse_volume_arg("-1 0") is None
    assert parse_volume_arg("42 2") is None
    assert parse_volume_arg("abc 0") is None


def test_model_defers_volume_during_speaking_and_shows_after_cooldown() -> None:
    model = IslandModel(lambda _t: (80.0, 18.0), 18.0)
    model.set_state("speaking")
    _step_model(model, 0.2)
    model.show_volume(76, False)
    _step_model(model, 0.3)
    assert not model.volume.active
    assert model.volume.has_pending

    model.set_state("idle")
    _step_model(model, BUSY_COOLDOWN_S - 0.3)
    assert not model.volume.active

    _step_model(model, 0.6)
    assert model.volume.active
    assert model.volume.percent == 76
    assert model.body_w > CAP_W


def test_bridge_and_process_forward_volume_event() -> None:
    class _FakeIsland:
        def __init__(self) -> None:
            self.volumes: list[tuple[int, bool]] = []

        def show_volume(self, percent: int, muted: bool) -> None:
            self.volumes.append((percent, muted))

        def __getattr__(self, _name: str):
            return lambda *args, **kwargs: None

    bus = UiEventBus()
    island = _FakeIsland()
    bridge = IslandBridge(bus, island)  # type: ignore[arg-type]
    bridge.start()
    bus.publish(VolumeIndicatorTriggered(38, True))
    assert island.volumes == [(38, True)]
    bridge.close()

    sent: list[str] = []
    proc = IslandProcess()
    proc._running = True  # type: ignore[attr-defined]
    proc._send = sent.append  # type: ignore[method-assign]
    proc.show_volume(38, True)
    assert sent == ["volume 38 1\n"]


def test_qml_and_quick_expose_volume_slider() -> None:
    qml = (ROOT / "friday/ui/island.qml").read_text(encoding="utf-8")
    quick = (ROOT / "friday/island_quick.py").read_text(encoding="utf-8")
    assert "id: volumeBox" in qml
    assert "id: volFill" in qml
    assert "backend.volumeAccent" in qml
    assert "backend.volumeLevel" in qml
    assert "backend.volumeLabel" in qml
    # Left icon is the island's own eyes/icon, no duplicate speaker icon or round knob
    vol_section = qml.split("id: volumeBox", 1)[1].split("id: notifBox", 1)[0]
    assert "PathSvg" not in vol_section
    assert "volFill.width - width / 2" not in vol_section
    assert "def volumeAlpha" in quick
    assert "def volumeLevel" in quick
    assert "def volumeAccent" in quick


def test_mute_blend_and_eye_squint_on_muted_volume() -> None:
    vol = IslandVolume()
    assert vol.mute_blend == 0.0
    vol.trigger(50, False)
    _step(vol, 0.30)
    assert vol.mute_blend == 0.0
    vol.trigger(50, True)
    _step(vol, 0.25)
    assert vol.mute_blend == 1.0
    vol.trigger(50, False)
    _step(vol, 0.25)
    assert vol.mute_blend == 0.0

    model = IslandModel(lambda _t: (80.0, 18.0), 18.0)
    model.set_look("eyes")
    assert model.dot_color != MUTED_COLOR
    _step_model(model, 0.5)
    open_expr = model._composed_eye_expression()
    model.show_volume(40, True)
    _step_model(model, 0.35)
    muted_expr = model._composed_eye_expression()
    assert model.volume.mute_blend > 0.9
    assert muted_expr.left.top_lid > open_expr.left.top_lid + 0.5
    assert muted_expr.right.top_lid > open_expr.right.top_lid + 0.5
    assert model.dot_color == MUTED_COLOR
