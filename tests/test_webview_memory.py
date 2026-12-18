"""Model native Windows events without a browser or a message loop."""
from types import SimpleNamespace
from unittest.mock import Mock, PropertyMock

from friday.webview_memory import WebViewMemory


class Event(list):
    def __iadd__(self, handler):
        self.append(handler)
        return self

    def fire(self):
        for handler in self:
            handler(None, None)


def form(core):
    return SimpleNamespace(
        Visible=True, WindowState="normal", Resize=Event(), VisibleChanged=Event(),
        Controls=[object(), SimpleNamespace(CoreWebView2=core)],
    )


def test_minimize_hide_and_restore_only_write_on_transitions():
    core = Mock()
    target = PropertyMock(return_value="normal")
    type(core).MemoryUsageTargetLevel = target
    window = form(core)
    policy = WebViewMemory(None)
    for _ in range(2):
        policy.attach(window, "minimized", "low", "normal")
    assert len(window.Resize) == len(window.VisibleChanged) == 1
    window.Resize.fire()
    window.WindowState = "minimized"
    window.Resize.fire()
    window.Visible = False
    window.VisibleChanged.fire()
    window.WindowState = "normal"
    window.Resize.fire()
    window.Visible = True
    window.VisibleChanged.fire()
    writes = [c.args for c in target.call_args_list if c.args]
    assert writes == [("low",), ("normal",)]


def test_page_loaded_while_hidden_and_reopened_from_tray():
    core = SimpleNamespace(MemoryUsageTargetLevel="normal")
    window = form(core)
    window.Visible = False
    WebViewMemory(None).attach(window, "minimized", "low", "normal")
    assert core.MemoryUsageTargetLevel == "low"
    window.Visible = True
    window.VisibleChanged.fire()
    assert core.MemoryUsageTargetLevel == "normal"


def test_missing_control_or_unsupported_runtime_does_not_break_resize():
    policy = WebViewMemory(None)
    window = form(None)
    policy.attach(window, "minimized", "low", "normal")
    assert not window.Resize
    core = Mock()
    type(core).MemoryUsageTargetLevel = PropertyMock(side_effect=RuntimeError)
    window.Controls[-1].CoreWebView2 = core
    policy.attach(window, "minimized", "low", "normal")
    window.WindowState = "minimized"
    window.Resize.fire()
    window.VisibleChanged.fire()
