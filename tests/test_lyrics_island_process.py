import base64

from friday.island_process import MAX_LYRIC_CHARS, IslandProcess


class FakeStdin:
    def __init__(self) -> None:
        self.lines: list[str] = []

    def write(self, line: str) -> None:
        self.lines.append(line)

    def flush(self) -> None:
        pass

    def close(self) -> None:
        pass


class FakeProc:
    def __init__(self) -> None:
        self.stdin = FakeStdin()
        self.stdout = iter(["ready\n"])

    def poll(self):
        return None

    def wait(self, timeout=None):
        return 0

    def terminate(self) -> None:
        pass

    def kill(self) -> None:
        pass


def _running() -> tuple[IslandProcess, list[str]]:
    proc = FakeProc()
    island = IslandProcess(spawn=lambda: proc)
    assert island.start()
    return island, proc.stdin.lines


def _b64(text: str) -> str:
    return base64.b64encode(text.encode("utf-8")).decode("ascii")


def test_lyrics_are_sent_as_base64() -> None:
    island, lines = _running()
    island.set_lyrics(3, "Привет", "Пока")
    assert lines == [f"lyric 3 {_b64('Привет')} {_b64('Пока')}\n"]


def test_empty_texts_are_sent_as_a_dash() -> None:
    island, lines = _running()
    island.set_lyrics(-1, "", "")
    assert lines == ["lyric -1 - -\n"]


def test_a_long_line_is_clipped() -> None:
    island, lines = _running()
    island.set_lyrics(0, "x" * 1000, "")
    fields = lines[0].split()
    assert len(base64.b64decode(fields[2])) == MAX_LYRIC_CHARS


def test_every_line_has_exactly_four_fields() -> None:
    island, lines = _running()
    island.set_lyrics(0, "two words here", "and more words")
    assert len(lines[0].split()) == 4


def test_invalid_values_are_ignored() -> None:
    island, lines = _running()
    island.set_lyrics("1", "a", "b")  # type: ignore[arg-type]
    island.set_lyrics(True, "a", "b")
    island.set_lyrics(0, None, "b")  # type: ignore[arg-type]
    island.set_lyrics(0, "a", None)  # type: ignore[arg-type]
    assert lines == []


def test_lyrics_before_start_are_ignored() -> None:
    island = IslandProcess(spawn=lambda: FakeProc())
    island.set_lyrics(0, "a", "b")
