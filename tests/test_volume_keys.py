"""Tests for global volume key hook decoding and suppression."""

from __future__ import annotations

from friday.volume_keys import (
    VK_VOLUME_DOWN,
    VK_VOLUME_MUTE,
    VK_VOLUME_UP,
    WM_KEYDOWN,
    WM_KEYUP,
    WM_SYSKEYDOWN,
    WM_SYSKEYUP,
    VolumeKeyHook,
    decode_volume_key,
)


def test_decode_volume_keys() -> None:
    assert decode_volume_key(WM_KEYDOWN, VK_VOLUME_UP) == ("up", "down")
    assert decode_volume_key(WM_SYSKEYDOWN, VK_VOLUME_DOWN) == ("down", "down")
    assert decode_volume_key(WM_KEYDOWN, VK_VOLUME_MUTE) == ("mute", "down")
    assert decode_volume_key(WM_KEYUP, VK_VOLUME_UP) == ("up", "up")
    assert decode_volume_key(WM_SYSKEYUP, VK_VOLUME_MUTE) == ("mute", "up")
    assert decode_volume_key(WM_KEYDOWN, 0x41) is None


def test_hook_suppresses_and_fires_only_when_enabled() -> None:
    seen: list[str] = []
    hook = VolumeKeyHook(seen.append, suppress=False)

    assert hook.handle(WM_KEYDOWN, VK_VOLUME_UP) is False
    assert hook.handle(WM_KEYUP, VK_VOLUME_UP) is False
    assert seen == []

    hook.set_suppress(True)
    assert hook.handle(WM_KEYDOWN, VK_VOLUME_UP) is True
    assert hook.handle(WM_KEYUP, VK_VOLUME_UP) is True
    assert hook.handle(WM_KEYDOWN, VK_VOLUME_MUTE) is True
    assert hook.handle(WM_KEYDOWN, 0x41) is False
    assert seen == ["up", "mute"]


def test_hook_leaves_the_keys_to_windows_while_it_cannot_handle_them() -> None:
    seen: list[str] = []
    ready = {"ok": False}
    hook = VolumeKeyHook(seen.append, suppress=True, can_handle=lambda: ready["ok"])

    assert hook.handle(WM_KEYDOWN, VK_VOLUME_UP) is False
    assert hook.handle(WM_KEYUP, VK_VOLUME_UP) is False
    assert seen == []

    ready["ok"] = True
    assert hook.handle(WM_KEYDOWN, VK_VOLUME_UP) is True
    assert seen == ["up"]
