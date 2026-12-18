"""Desktop window (PyWebView). Glue only; checked live, no unit tests.

`python -m friday.window` opens the window with a short demo dialogue.
"""

from __future__ import annotations

import json
import logging
import threading
import time
from collections.abc import Sequence
from pathlib import Path

from friday.circles_style import CIRCLE_STYLES
from friday.window_lifecycle import WindowLifecycle
from friday.window_fade import WindowFade
from friday.window_reveal import WindowReveal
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


def page_ready_script(circle_styles: Sequence[str] = CIRCLE_STYLES) -> str:
    """JS probe for UiBridge: ready only when UI, all circles styles and zero load errors."""
    wanted = json.dumps(list(circle_styles))
    return (
        "(typeof window.fridayUi === 'object'"
        " && typeof window.fridayCircles === 'object'"
        " && typeof window.fridayCircles.hasAll === 'function'"
        f" && window.fridayCircles.hasAll({wanted})"
        " && (!window.__fridayErrors || window.__fridayErrors.length === 0))"
        " ? 'ready'"
        " : [document.readyState,"
        " location.href,"
        " 'level=' + typeof window.fridayLevel,"
        " 'circles=' + (window.fridayCircles && typeof window.fridayCircles.registered === 'function'"
        " ? window.fridayCircles.registered().join(',') : typeof window.fridayCircles),"
        " 'scripts=' + document.scripts.length,"
        " 'errors=' + JSON.stringify(window.__fridayErrors || 'none')].join(' | ')"
    )


def run_window(
    bus: UiEventBus,
    api: WindowApi | None = None,
    controls: WindowControls | None = None,
    lifecycle: WindowLifecycle | None = None,
    wait_for_assistant: bool = False,
) -> None:
    """Show the window and block until it is closed. Must run on the main thread.

    `wait_for_assistant`: keep the window hidden until the assistant has loaded its models.
    """
    import webview
    from friday.win_backdrop import Backdrop
    from friday.win_center import center_window
    from friday.win_cloak import WindowCloak
    from friday.win_fade import FormOpacity
    from friday.win_focus import WindowFocus
    from friday.win_minimize import WindowMotion
    from friday.webview_memory import WebViewMemory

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

    def browse_exe() -> str:
        dialog_type = getattr(getattr(webview, "FileDialog", None), "OPEN", None)
        if dialog_type is None:
            dialog_type = getattr(webview, "OPEN_DIALOG", 10)
        try:
            picked = window.create_file_dialog(
                dialog_type,
                allow_multiple=False,
                file_types=("Executable (*.exe)", "All files (*.*)"),
            )
        except Exception:
            logger.exception("file dialog failed")
            return ""
        if not picked:
            return ""
        first = picked[0] if isinstance(picked, (list, tuple)) else picked
        return str(first) if first else ""

    if controls is not None:
        controls.bind(
            minimize_window,
            lifecycle.hide if lifecycle is not None else window.destroy,
            window.resize,
            browse_exe=browse_exe,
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
    reveal = WindowReveal(lambda: fade.appear(cloak.uncloak), wait_for_assistant=wait_for_assistant)

    assistant_announced = False

    def on_assistant_state(event: object) -> None:
        nonlocal assistant_announced
        if isinstance(event, StateChanged) and event.state is not State.LOADING:
            if not assistant_announced:  # one line in the log, not one per state change
                assistant_announced = True
                logger.info("window: the assistant is ready (%s), the window may be shown", event.state.value)
            reveal.assistant_ready()

    if wait_for_assistant:
        bus.subscribe(on_assistant_state)  # the bus replays the last state, so none is missed

    centered = False

    def on_before_show() -> None:
        nonlocal centered
        reveal.arm(cloak.cloak())
        if not centered:
            centered = True
            center_window(window)
        motion.attach(fade.minimize)

    def show_window() -> None:
        reveal.reveal()  # the tray "open" must work even before the window is ready
        fade.show()

    window.events.before_show += on_before_show
    if lifecycle is not None:
        lifecycle.bind(show_window, fade.hide, window.destroy)
        window.events.closing += lifecycle.on_closing
    last_state: list[str] = []

    ready_js = page_ready_script()

    def page_ready() -> bool:
        state = window.evaluate_js(ready_js)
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
    backdrop = Backdrop(window, TITLE, on_ready=reveal.ready, opacity=0.0)
    window.events.loaded += bridge.mark_ready
    window.events.loaded += backdrop.start
    memory = WebViewMemory(window)
    window.events.loaded += memory.start
    try:
        webview.start()
    finally:
        reveal.close()
        fade.close()
        bus.unsubscribe(bridge.on_event)
        bus.unsubscribe(on_assistant_state)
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
