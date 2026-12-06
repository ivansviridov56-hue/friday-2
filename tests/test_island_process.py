import io
import subprocess
import base64

from friday.island_process import IslandProcess
from friday.music_spectrum import SpectrumFrame


class FakeStdin:
    def __init__(self, fail: bool = False) -> None:
        self.lines: list[str] = []
        self.closed = False
        self.fail = fail

    def write(self, text: str) -> None:
        if self.fail:
            raise BrokenPipeError
        self.lines.append(text)

    def flush(self) -> None:
        pass

    def close(self) -> None:
        self.closed = True


class FakeProc:
    def __init__(
        self,
        output: str = "ready\n",
        returncode=None,
        hang: bool = False,
        fail_write: bool = False,
    ) -> None:
        self.stdin = FakeStdin(fail_write)
        self.stdout = io.StringIO(output)
        self.returncode = returncode
        self.hang = hang
        self.terminated = False

    def poll(self):
        return self.returncode

    def wait(self, timeout: float = 0.0):
        if self.hang and not self.terminated:
            raise subprocess.TimeoutExpired("island", timeout)
        self.returncode = 0
        return 0

    def terminate(self) -> None:
        self.terminated = True
        self.returncode = -15

    def kill(self) -> None:
        self.returncode = -9


def make(proc: FakeProc) -> IslandProcess:
    return IslandProcess(spawn=lambda: proc)


def test_start_succeeds_on_ready():
    island = make(FakeProc())
    assert island.start() is True
    assert island.is_running


def test_start_fails_when_spawn_raises():
    def boom():
        raise OSError("no python")

    island = IslandProcess(spawn=boom)
    assert island.start() is False
    assert not island.is_running


def test_start_fails_when_process_ends_without_ready():
    island = make(FakeProc(output="", returncode=1))
    assert island.start() is False
    assert not island.is_running


def test_set_state_writes_a_line():
    proc = FakeProc()
    island = make(proc)
    island.start()
    island.set_state("listening")
    assert proc.stdin.lines == ["state listening\n"]


def test_set_state_before_start_is_ignored():
    proc = FakeProc()
    island = make(proc)
    island.set_state("listening")
    assert proc.stdin.lines == []


def test_non_string_state_is_ignored():
    proc = FakeProc()
    island = make(proc)
    island.start()
    island.set_state(None)  # type: ignore[arg-type]
    assert proc.stdin.lines == []


def test_state_with_whitespace_is_ignored():
    proc = FakeProc()
    island = make(proc)
    island.start()
    island.set_state("quit\nstate x")
    assert proc.stdin.lines == []


def test_stop_sends_quit_and_closes_stdin():
    proc = FakeProc()
    island = make(proc)
    island.start()
    island.stop()
    assert proc.stdin.lines == ["quit\n"]
    assert proc.stdin.closed
    assert not island.is_running


def test_stop_terminates_a_hanging_process():
    proc = FakeProc(hang=True)
    island = make(proc)
    island.start()
    island.stop()
    assert proc.terminated


def test_broken_pipe_marks_the_island_not_running():
    proc = FakeProc(fail_write=True)
    island = make(proc)
    island.start()
    island.set_state("idle")
    assert not island.is_running


def test_stop_without_start_is_safe():
    IslandProcess(spawn=lambda: FakeProc()).stop()


def test_set_state_after_stop_is_ignored():
    proc = FakeProc()
    island = make(proc)
    island.start()
    island.stop()
    island.set_state("idle")
    assert proc.stdin.lines == ["quit\n"]


def test_set_theme_writes_a_line():
    proc = FakeProc()
    island = make(proc)
    island.start()
    island.set_theme("windows")
    assert proc.stdin.lines == ["theme windows\n"]


def test_set_theme_before_start_is_ignored():
    proc = FakeProc()
    island = make(proc)
    island.set_theme("windows")
    assert proc.stdin.lines == []


def test_theme_with_whitespace_is_ignored():
    proc = FakeProc()
    island = make(proc)
    island.start()
    island.set_theme("windows\nquit")
    assert proc.stdin.lines == []


def test_show_text_sends_decodable_base64():
    proc = FakeProc()
    island = make(proc)
    island.start()
    island.show_text("Привет\nмир")
    line = proc.stdin.lines[0]
    assert line.startswith("text ") and line.endswith("\n")
    assert base64.b64decode(line[5:-1]).decode("utf-8") == "Привет\nмир"


def test_empty_text_is_ignored():
    proc = FakeProc()
    island = make(proc)
    island.start()
    island.show_text("   ")
    assert proc.stdin.lines == []


def test_show_text_before_start_is_ignored():
    proc = FakeProc()
    island = make(proc)
    island.show_text("привет")
    assert proc.stdin.lines == []


def test_clear_text_writes_a_line():
    proc = FakeProc()
    island = make(proc)
    island.start()
    island.clear_text()
    assert proc.stdin.lines == ["clear\n"]


def test_set_edge_and_spectrum_write_lines():
    proc = FakeProc()
    island = make(proc)
    island.start()
    island.set_edge("bars")
    island.set_edge("bars\nquit")
    island.set_spectrum(SpectrumFrame((0.0,) * 10, 0.0, 0.0, 0.0, False))
    island.set_spectrum(SpectrumFrame((0.5,) * 10, 0.7, 0.4, 0.2, True))
    assert proc.stdin.lines[0] == "edge bars\n"
    assert proc.stdin.lines[1] == "eq 0\n"
    assert proc.stdin.lines[2].startswith("eq 1 0.700 0.400 0.200 ")


def test_set_eye_music_writes_line_and_ignores_bad_values():
    proc = FakeProc()
    island = make(proc)
    island.start()
    island.set_eye_music("groove")
    island.set_eye_music("groove\nquit")
    island.set_eye_music("")
    island.set_eye_music(None)  # type: ignore[arg-type]
    assert proc.stdin.lines == ["eyemusic groove\n"]


def test_set_eye_bass_writes_line_and_ignores_bad_values():
    proc = FakeProc()
    island = make(proc)
    island.start()
    island.set_eye_bass("wink")
    island.set_eye_bass("wink\nquit")
    island.set_eye_bass("")
    island.set_eye_bass(None)  # type: ignore[arg-type]
    assert proc.stdin.lines == ["eyebass wink\n"]


def test_set_sensitivities_write_lines_and_ignore_bad_values():
    proc = FakeProc()
    island = make(proc)
    island.start()
    island.set_eye_sensitivity(75)
    island.set_edge_sensitivity(25)
    for bad in (-1, 101, True, None, "50", float("nan")):
        island.set_eye_sensitivity(bad)  # type: ignore[arg-type]
        island.set_edge_sensitivity(bad)  # type: ignore[arg-type]
    assert proc.stdin.lines == ["eyesens 75\n", "edgesens 25\n"]


def test_set_mic_level_writes_line_and_ignores_bad_values():
    proc = FakeProc()
    island = make(proc)
    island.start()
    island.set_mic_level(0.4567)
    island.set_mic_level(-0.5)
    island.set_mic_level(2.5)
    for bad in (True, None, "0.5", float("nan"), float("inf")):
        island.set_mic_level(bad)  # type: ignore[arg-type]
    assert proc.stdin.lines == ["level 0.457\n", "level 0.000\n", "level 1.000\n"]


def test_set_island_transparency_writes_line_and_ignores_bad_values():
    proc = FakeProc()
    island = make(proc)
    island.start()
    island.set_island_transparency(40)
    for bad in (-1, 101, True, None, "50", float("nan")):
        island.set_island_transparency(bad)  # type: ignore[arg-type]
    assert proc.stdin.lines == ["islandtr 40\n"]


def test_show_indicator_writes_encoded_line() -> None:
    proc = FakeProc()
    island = make(proc)
    island.start()
    island.show_indicator("language", "RU", True)
    island.show_indicator("caps", "CAPS ВЫКЛ", False)
    assert proc.stdin.lines == [
        f"indicator language 1 {base64.b64encode(b'RU').decode('ascii')}\n",
        f"indicator caps 0 {'CAPS ВЫКЛ'.encode('utf-8') and base64.b64encode('CAPS ВЫКЛ'.encode('utf-8')).decode('ascii')}\n",
    ]


def test_show_notification_style_and_stdout_action_callback() -> None:
    proc = FakeProc(output="ready\nnotif open 45425\nnotif dismiss 10\n")
    actions: list[tuple[str, int]] = []
    island = make(proc)
    island.set_notif_handler(lambda act, nid: actions.append((act, nid)))
    island.start()
    island.set_notif_style("compact")
    island.show_notification(45425, "Unigram", "Title", "Body", "")
    island.stop()

    assert proc.stdin.lines[0] == "notifstyle compact\n"
    assert proc.stdin.lines[1].startswith("notif 45425 ")
    assert actions == [("open", 45425), ("dismiss", 10)]
