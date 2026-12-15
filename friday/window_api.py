"""Methods the page can call as window.pywebview.api.<name>(...).

Keep this class thin: every public method is reachable from the page, so it only
forwards to other modules. Attributes start with an underscore on purpose (PyWebView
does not expose those).
"""

from __future__ import annotations

import logging
import math
from collections.abc import Callable
from typing import TYPE_CHECKING

from friday.settings_service import SettingsService
from friday.text_input import TextInput
from friday.window_controls import WindowControls

if TYPE_CHECKING:
    from friday.desktop_shortcut import ShortcutResult

log = logging.getLogger(__name__)


def _is_number(value: object) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


class WindowApi:
    def __init__(
        self,
        text_input: TextInput,
        controls: WindowControls,
        settings: SettingsService | None = None,
        music_toggle: Callable[[], None] | None = None,
        *,
        autostart_reader: Callable[[], bool] | None = None,
        autostart_writer: Callable[[bool], bool] | None = None,
        shortcut_installer: Callable[[], ShortcutResult] | None = None,
    ) -> None:
        self._text_input = text_input
        self._controls = controls
        self._settings = settings
        self._music_toggle = music_toggle
        self._autostart_reader = autostart_reader
        self._autostart_writer = autostart_writer
        self._shortcut_installer = shortcut_installer

    def submit_text(self, text: object) -> bool:
        if not isinstance(text, str):
            return False
        return self._text_input.submit(text)

    def toggle_music(self) -> bool:
        """A click on the music circle: pause or resume Yandex Music."""
        if self._music_toggle is None:
            return False
        self._music_toggle()
        return True

    def minimize_window(self) -> bool:
        return self._controls.minimize()

    def close_window(self) -> bool:
        return self._controls.close()

    def resize_window(self, width: object, height: object) -> bool:
        if not (_is_number(width) and _is_number(height)):
            return False
        return self._controls.resize(float(width), float(height))  # type: ignore[arg-type]

    def get_settings(self) -> dict:
        if self._settings is None:
            return {}
        return self._settings.snapshot()

    def set_theme(self, name: object) -> bool:
        if self._settings is None or not isinstance(name, str):
            return False
        return self._settings.set_theme(name)

    def set_circles_style(self, name: object) -> bool:
        if self._settings is None or not isinstance(name, str):
            return False
        return self._settings.set_circles(name)

    def set_island_look(self, name: object) -> bool:
        if self._settings is None or not isinstance(name, str):
            return False
        return self._settings.set_island_look(name)

    def set_island_edge(self, name: object) -> bool:
        if self._settings is None or not isinstance(name, str):
            return False
        return self._settings.set_island_edge(name)

    def set_eye_music(self, name: object) -> bool:
        if self._settings is None or not isinstance(name, str):
            return False
        return self._settings.set_eye_music(name)

    def set_eye_bass(self, name: object) -> bool:
        if self._settings is None or not isinstance(name, str):
            return False
        return self._settings.set_eye_bass(name)

    def set_lyrics(self, name: object) -> bool:
        if self._settings is None or not isinstance(name, str):
            return False
        return self._settings.set_lyrics(name)

    def set_island_expand(self, name: object) -> bool:
        if self._settings is None or not isinstance(name, str):
            return False
        return self._settings.set_island_expand(name)

    def set_island_hotkey(self, text: object) -> bool:
        if self._settings is None or not isinstance(text, str):
            return False
        return self._settings.set_island_hotkey(text)

    def set_transparency(self, percent: object, save: object = True) -> bool:
        if (
            self._settings is None
            or not _is_number(percent)
            or not isinstance(save, bool)
        ):
            return False
        return self._settings.set_transparency(percent, save=save)

    def set_island_transparency(self, percent: object, save: object = True) -> bool:
        if (
            self._settings is None
            or not _is_number(percent)
            or not isinstance(save, bool)
        ):
            return False
        return self._settings.set_island_transparency(percent, save=save)

    def set_eye_sensitivity(self, percent: object, save: object = True) -> bool:
        if (
            self._settings is None
            or not _is_number(percent)
            or not isinstance(save, bool)
        ):
            return False
        return self._settings.set_eye_sensitivity(percent, save=save)

    def set_edge_sensitivity(self, percent: object, save: object = True) -> bool:
        if (
            self._settings is None
            or not _is_number(percent)
            or not isinstance(save, bool)
        ):
            return False
        return self._settings.set_edge_sensitivity(percent, save=save)

    def set_island_view(self, name: object) -> bool:
        if self._settings is None or not isinstance(name, str):
            return False
        return self._settings.set_island_view(name)

    def set_island_edge_look(self, name: object) -> bool:
        if self._settings is None or not isinstance(name, str):
            return False
        return self._settings.set_island_edge_look(name)

    def set_island_noise(self, name: object) -> bool:
        if self._settings is None or not isinstance(name, str):
            return False
        return self._settings.set_island_noise(name)

    def set_island_glass(self, name: object) -> bool:
        if self._settings is None or not isinstance(name, str):
            return False
        return self._settings.set_island_glass(name)

    def set_island_notifications(self, name: object) -> bool:
        if self._settings is None or not isinstance(name, str):
            return False
        return self._settings.set_island_notifications(name)

    def set_island_notif_style(self, name: object) -> bool:
        if self._settings is None or not isinstance(name, str):
            return False
        return self._settings.set_island_notif_style(name)

    def set_island_language(self, name: object) -> bool:
        if self._settings is None or not isinstance(name, str):
            return False
        return self._settings.set_island_language(name)

    def set_island_caps(self, name: object) -> bool:
        if self._settings is None or not isinstance(name, str):
            return False
        return self._settings.set_island_caps(name)

    def set_island_volume(self, name: object) -> bool:
        if self._settings is None or not isinstance(name, str):
            return False
        return self._settings.set_island_volume(name)

    def set_island_volume_osd(self, name: object) -> bool:
        if self._settings is None or not isinstance(name, str):
            return False
        return self._settings.set_island_volume_osd(name)

    def set_weather_cities(self, raw: object) -> bool:
        if self._settings is None or not isinstance(raw, str):
            return False
        return self._settings.set_weather_cities(raw)

    def set_launcher_targets(self, raw: object) -> bool:
        if self._settings is None:
            return False
        return self._settings.set_launcher_targets(raw)

    def set_launcher_scenes(self, raw: object, aliases: object = None) -> bool:
        if self._settings is None:
            return False
        return self._settings.set_launcher_scenes(raw, aliases=aliases)

    def browse_launcher_exe(self) -> str:
        return self._controls.browse_exe()

    def get_system_integration(self) -> dict:
        enabled = False
        if self._autostart_reader is not None:
            try:
                enabled = bool(self._autostart_reader())
            except Exception:
                log.warning("could not read autostart state", exc_info=True)
        return {
            "autostart": enabled,
            "autostart_supported": (
                self._autostart_reader is not None and self._autostart_writer is not None
            ),
            "shortcuts_supported": self._shortcut_installer is not None,
        }

    def set_autostart(self, enabled: object) -> dict:
        if not isinstance(enabled, bool):
            return {"ok": False, "enabled": False, "error": "Некорректное значение"}
        if self._autostart_writer is None:
            return {"ok": False, "enabled": False, "error": "Недоступно на этой системе"}
        try:
            actual = bool(self._autostart_writer(enabled))
            return {"ok": True, "enabled": actual, "error": ""}
        except Exception as exc:
            log.warning("could not update autostart: %s", exc)
            current = False
            if self._autostart_reader is not None:
                try:
                    current = bool(self._autostart_reader())
                except Exception:
                    pass
            return {"ok": False, "enabled": current, "error": str(exc)}

    def create_desktop_shortcuts(self) -> dict:
        if self._shortcut_installer is None:
            return {"ok": False, "desktop": False, "start_menu": False, "error": "Недоступно на этой системе"}
        try:
            result = self._shortcut_installer()
        except Exception as exc:
            log.warning("shortcut installation failed: %s", exc)
            return {"ok": False, "desktop": False, "start_menu": False, "error": str(exc)}
        return {
            "ok": bool(result.ok),
            "desktop": result.desktop_path is not None,
            "start_menu": result.start_menu_path is not None,
            "error": "; ".join(result.errors),
        }
