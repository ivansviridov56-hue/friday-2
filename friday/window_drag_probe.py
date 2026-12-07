"""Probe for the jerky window drag: which way of moving the window is smooth?

Run: python -m friday.window_drag_probe
A frameless window like the real one (transparent, blurred background) with three
strips. Drag the window by each strip for a few seconds and compare:
  A  the way the app moves it now (pywebview, one SetWindowPos per mouse move)
  B  native move through Windows, ReleaseCapture + SendMessage
  C  native move through Windows, PostMessage
Tell which strips are smooth, and whether B / C move the window at all. The text under
the strips shows what each call returned. Nothing is saved to disk.
"""

from __future__ import annotations

import logging

from friday.win_backdrop import Backdrop
from friday.win_native_drag import MODE_POST, MODE_SEND, begin_native_drag

log = logging.getLogger(__name__)

TITLE = "Friday drag probe"

HTML = """<!doctype html><html><head><meta charset="utf-8"><style>
html, body { margin: 0; height: 100%; background: transparent; color: #e8e8e8;
  font: 14px "Segoe UI", sans-serif; user-select: none; }
.card { margin: 14px; padding: 14px; border-radius: 16px; background: rgba(20, 22, 26, 0.35); }
.strip { height: 54px; margin: 10px 0; border-radius: 10px; display: flex;
  align-items: center; padding: 0 14px; cursor: grab; }
#a { background: rgba(80, 140, 255, 0.45); }
#b { background: rgba(90, 200, 120, 0.45); }
#c { background: rgba(240, 170, 60, 0.45); }
#log { margin-top: 8px; font-size: 12px; opacity: 0.8; min-height: 36px; }
button { float: right; border: 0; border-radius: 8px; padding: 6px 12px; cursor: pointer; }
</style></head><body><div class="card">
<button onclick="pywebview.api.quit()">Закрыть</button>
<div>Тяните окно за каждую полосу и сравните плавность</div>
<div id="a" class="strip pywebview-drag-region">A: как сейчас (pywebview)</div>
<div id="b" class="strip">B: Windows, ReleaseCapture + SendMessage</div>
<div id="c" class="strip">C: Windows, PostMessage</div>
<div id="log"></div></div>
<script>
function hook(id, method) {
  document.getElementById(id).addEventListener("mousedown", async (event) => {
    if (event.button !== 0) { return; }
    const result = await pywebview.api[method]();
    document.getElementById("log").textContent = id.toUpperCase() + ": " + result;
  });
}
hook("b", "drag_send");
hook("c", "drag_post");
</script></body></html>"""


class ProbeApi:
    def __init__(self) -> None:
        self.window: object | None = None

    def _hwnd(self) -> int:
        native = getattr(self.window, "native", None)
        return int(native.Handle.ToInt64()) if native is not None else 0

    def _drag(self, mode: str) -> str:
        try:
            started = begin_native_drag(self._hwnd(), mode)
        except Exception as exc:  # a probe: show every failure
            log.exception("native drag failed")
            return f"error {exc!r}"
        return "started" if started else "could not start"

    def drag_send(self) -> str:
        return self._drag(MODE_SEND)

    def drag_post(self) -> str:
        return self._drag(MODE_POST)

    def quit(self) -> None:
        if self.window is not None:
            self.window.destroy()  # type: ignore[attr-defined]


def main() -> None:
    import webview

    logging.basicConfig(level=logging.INFO)
    api = ProbeApi()
    window = webview.create_window(
        TITLE,
        html=HTML,
        width=520,
        height=330,
        background_color="#14161a",
        js_api=api,
        frameless=True,
        easy_drag=False,
        transparent=True,
    )
    api.window = window
    backdrop = Backdrop(window, TITLE)
    window.events.loaded += backdrop.start
    webview.start()


if __name__ == "__main__":
    main()
