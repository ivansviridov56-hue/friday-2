"""Desktop window (PyWebView). Glue only; checked live, no unit tests.

`python -m friday.window` opens the window with a short demo dialogue.
"""

from __future__ import annotations

import logging
import threading
import time
from pathlib import Path

from friday.window_lifecycle import WindowLifecycle
from friday.window_fade import WindowFade
from friday.window_reveal import WindowReveal
from friday.backdrop_tint import BackdropTint
from friday.text_input import TextInput
from friday.window_api import WindowApi
from friday.window_controls import WindowControls
from friday.ui_bridge import UiBridge
from friday.ui_events import (
    CirclesStyleChanged,
    MessageAdded,
    State,
    StateChanged,
    ThemeChanged,
    UiEventBus,
)

logger = logging.getLogger(__name__)

HTML_PATH = Path(__file__).resolve().parent / "ui" / "index.html"

TITLE = "Пятница"


def run_window(
    bus: UiEventBus,
    api: WindowApi | None = None,
    controls: WindowControls | None = None,
    lifecycle: WindowLifecycle | None = None,
) -> None:
    """Show the window and block until it is closed. Must run on the main thread."""
    import webview
    from friday.win_backdrop import Backdrop
    from friday.win_cloak import WindowCloak
    from friday.win_fade import FormOpacity
    from friday.win_focus import WindowFocus
    from friday.win_minimize import WindowMotion

    window = webview.create_window(
        TITLE,
        url=str(HTML_PATH),
        width=1000,
        height=640,
        background_color="#14161a",
        js_api=api,
        frameless=True,
        easy_drag=False,
        transparent=True,
    )
    if window is None:
        raise RuntimeError("could not create the window")

    def minimize_window() -> None:
        if motion.attached:
            fade.minimize()
        else:
            window.minimize()

    if controls is not None:
        controls.bind(
            minimize_window,
            lifecycle.hide if lifecycle is not None else window.destroy,
            window.resize,
        )
    cloak = WindowCloak(window)
    motion = WindowMotion(window)
    fade = WindowFade(
        FormOpacity(window),
        window.show,
        window.hide,
        motion=motion,
        activate=WindowFocus(window).activate,
    )
    reveal = WindowReveal(lambda: fade.appear(cloak.uncloak))

    def on_before_show() -> None:
        reveal.arm(cloak.cloak())
        motion.attach(fade.minimize)

    def show_window() -> None:
        reveal.reveal()  # the tray "open" must work even before the window is ready
        fade.show()

    window.events.before_show += on_before_show
    if lifecycle is not None:
        lifecycle.bind(show_window, fade.hide, window.destroy)
        window.events.closing += lifecycle.on_closing
    last_state: list[str] = []

    def page_ready() -> bool:
        state = window.evaluate_js(
            "typeof window.fridayUi === 'object' ? 'ready' : [document.readyState, "
            "location.href, 'level=' + typeof window.fridayLevel, "
            "'scripts=' + document.scripts.length, "
            "'errors=' + JSON.stringify(window.__fridayErrors || 'none')].join(' | ')"
        )
        if state == "ready":
            return True
        if [state] != last_state:  # log a change only, not every retry
            last_state[:] = [state]
            logger.info("window: page is not ready yet (%s)", state)
        return False

    bridge = UiBridge(
        window.evaluate_js,
        page_ready,
        recover=lambda: window.evaluate_js("location.reload()"),
    )
    bus.subscribe(bridge.on_event)
    backdrop = Backdrop(window, TITLE, on_ready=reveal.ready)
    tint = BackdropTint(backdrop.set_tint)
    bus.subscribe(tint.on_event)
    window.events.loaded += bridge.mark_ready
    window.events.loaded += backdrop.start
    try:
        webview.start()
    finally:
        reveal.close()
        fade.close()
        bus.unsubscribe(bridge.on_event)
        bus.unsubscribe(tint.on_event)
        if controls is not None:
            controls.unbind()
        if lifecycle is not None:
            lifecycle.unbind()


def _demo(bus: UiEventBus) -> None:
    time.sleep(1.5)
    bus.publish(StateChanged(State.LISTENING))
    time.sleep(1.5)
    bus.publish(StateChanged(State.THINKING))
    bus.publish(MessageAdded("user", "Привет, как дела?"))
    time.sleep(1.5)
    bus.publish(MessageAdded("assistant", "Привет! Всё хорошо, а у тебя?"))
    bus.publish(StateChanged(State.SPEAKING))
    time.sleep(2)
    bus.publish(StateChanged(State.IDLE))


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    bus = UiEventBus()
    bus.publish(CirclesStyleChanged("classic"))
    bus.publish(ThemeChanged("classic"))
    threading.Thread(target=_demo, args=(bus,), daemon=True).start()
    controls = WindowControls()
    run_window(bus, WindowApi(TextInput(), controls), controls)


if __name__ == "__main__":
    main()
