"""Ask WebView2 to reduce memory while the main form is hidden or minimized."""
from __future__ import annotations

import logging
from typing import Any

log = logging.getLogger(__name__)


class WebViewMemory:
    """Keep the page and its event bridge running across tray and taskbar changes."""

    def __init__(self, window: Any) -> None:
        self._window = window
        self._attached = False

    def start(self) -> None:
        """The page-loaded callback can run off the WinForms thread and repeat."""
        try:
            from System import Action
            from System.Windows.Forms import FormWindowState
            from Microsoft.Web.WebView2.Core import CoreWebView2MemoryUsageTargetLevel as Level

            form = self._window.native
            form.BeginInvoke(Action(lambda: self.attach(
                form, FormWindowState.Minimized, Level.Low, Level.Normal
            )))
        except Exception:
            log.info("WebView2 memory control unavailable; keeping default behavior")

    def attach(self, form: Any, minimized: Any, low: Any, normal: Any) -> None:
        """Subscribe once on the UI thread, after the browser has initialized."""
        if self._attached:
            return
        try:
            for control in form.Controls:
                core = getattr(control, "CoreWebView2", None)
                if core is not None:
                    break
            else:
                log.info("WebView2 control not found")
                return
            current = core.MemoryUsageTargetLevel

            def update(*_args: Any) -> None:
                nonlocal current
                try:
                    hidden = not form.Visible or form.WindowState == minimized
                    target = low if hidden else normal
                    if current != target:
                        core.MemoryUsageTargetLevel = target
                        current = target
                        log.info("WebView2 memory target: %s", target)
                except Exception:
                    log.debug("WebView2 memory update unavailable", exc_info=True)

            form.Resize += update
            form.VisibleChanged += update
            self._attached = True
            update()
        except Exception:
            log.info("WebView2 memory target unavailable; keeping default behavior")
