import io

import pytest

pytest.importorskip("PySide6")

from friday import island_quick  # noqa: E402


class _Sig:
    def __init__(self):
        self.calls = []

    def emit(self, *args):
        self.calls.append(args)


class _Cmds:
    def __init__(self):
        self.view = _Sig()

    def __getattr__(self, name):
        return _Sig()


def read(monkeypatch, text):
    cmds = _Cmds()
    monkeypatch.setattr("sys.stdin", io.StringIO(text))
    island_quick._read_stdin(cmds)  # type: ignore[arg-type]
    return cmds.view.calls


def test_view_line_is_parsed(monkeypatch):
    assert read(monkeypatch, "view matte rim light\n") == [("matte", "rim", "light")]


def test_bad_view_lines_are_ignored(monkeypatch):
    assert read(monkeypatch, "view matte rim\nview\nview a b c d\n") == []
