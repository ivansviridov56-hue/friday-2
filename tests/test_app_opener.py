"""Tests for AUMID validation, window matching, and notification app launch fallback."""

from __future__ import annotations

from friday.app_opener import is_safe_aumid, open_notification_app, window_matches_app


def test_is_safe_aumid_allows_real_ids_and_blocks_shell_chars() -> None:
    assert is_safe_aumid("38833FF26BA1D.UnigramPreview_g9c9v27vpyspw!App")
    assert is_safe_aumid("AnthropicPBC.Claude_fnn82j28hfe8t!Claude")
    assert is_safe_aumid("com.nvidia.nvapp")
    assert is_safe_aumid("Microsoft.ScreenSketch_8wekyb3d8bbwe!App")

    assert not is_safe_aumid("")
    assert not is_safe_aumid("App with spaces")
    assert not is_safe_aumid('bad"quote')
    assert not is_safe_aumid("bad&cmd")


def test_window_matches_app_matches_title_exe_or_aumid_tokens() -> None:
    assert window_matches_app("Telegram (12)", "Unigram", "Unigram", "")
    assert window_matches_app("friday-2", "Claude", "Claude", "AnthropicPBC.Claude_123!Claude")
    assert window_matches_app("NVIDIA App", "nvapp", "NVIDIA App", "com.nvidia.nvapp")
    assert not window_matches_app("Notepad", "notepad", "Unigram", "38833FF26BA1D.UnigramPreview!App")


def test_open_notification_app_prefers_apps_folder_then_falls_back_to_window_focus() -> None:
    calls: list[tuple[str, str]] = []

    ok = open_notification_app(
        "AnthropicPBC.Claude_fnn82j28hfe8t!Claude",
        "Claude",
        launcher=lambda a: calls.append(("launch", a)) or True,
        focuser=lambda n, a: calls.append(("focus", f"{n}:{a}")) or True,
    )
    assert ok
    assert calls == [("launch", "AnthropicPBC.Claude_fnn82j28hfe8t!Claude")]

    calls.clear()
    ok2 = open_notification_app(
        "com.nvidia.nvapp",
        "NVIDIA App",
        launcher=lambda a: calls.append(("launch", a)) or False,
        focuser=lambda n, a: calls.append(("focus", f"{n}:{a}")) or True,
    )
    assert ok2
    assert calls == [
        ("launch", "com.nvidia.nvapp"),
        ("focus", "NVIDIA App:com.nvidia.nvapp"),
    ]
