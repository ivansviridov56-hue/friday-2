import logging
from pathlib import Path

from friday.perf_probe import PerfProbe, perf_enabled

UI = Path(__file__).resolve().parent.parent / "friday" / "ui"
PROBE_JS = (UI / "perf_probe.js").read_text(encoding="utf-8")
INDEX = (UI / "index.html").read_text(encoding="utf-8")


def test_probe_is_off_by_default():
    assert perf_enabled({}) is False
    assert perf_enabled({"FRIDAY_PERF": "0"}) is False
    assert perf_enabled({"FRIDAY_PERF": "1"}) is True


def test_probe_script_is_not_part_of_the_page():
    assert "perf_probe" not in INDEX


def test_probe_script_measures_what_we_need_and_never_reads_track_text():
    for needle in ("longtask", "long-animation-frame", "frame-gap", "pointerenter", "click", "transitionstart", "styleAndLayoutStart", "scripts=", "hasFocus", "visibilitychange"):
        assert needle in PROBE_JS
    assert "textContent" not in PROBE_JS
    assert "innerHTML" not in PROBE_JS


def test_install_runs_the_probe_script_once_per_call():
    scripts = []
    probe = PerfProbe(lambda js: scripts.append(js))
    probe.install()
    assert scripts == [PROBE_JS]


def test_poll_logs_each_line_with_prefix(caplog):
    probe = PerfProbe(lambda js: "120ms EVENT hover-in\n480ms longtask 95ms")
    with caplog.at_level(logging.INFO, logger="friday.perf_probe"):
        probe.poll_once()
    assert "perf: 120ms EVENT hover-in" in caplog.text
    assert "perf: 480ms longtask 95ms" in caplog.text


def test_poll_ignores_empty_none_and_errors(caplog):
    for result in ("", None):
        PerfProbe(lambda js, r=result: r).poll_once()

    def boom(js):
        raise RuntimeError("page is gone")

    PerfProbe(boom).poll_once()
    assert "perf:" not in caplog.text


def test_perf_css_names_are_parsed_and_unknown_ones_ignored():
    from friday.perf_probe import PERF_CSS, perf_css_names

    assert perf_css_names({}) == []
    assert perf_css_names({"FRIDAY_PERF_CSS": " Circles , orb ,nope"}) == ["circles", "orb"]
    assert set(PERF_CSS) == {"circles", "orb", "spin", "sheen", "scale", "tipshadow"}


def test_install_adds_a_style_element_for_the_chosen_variants():
    scripts = []
    probe = PerfProbe(lambda js: scripts.append(js), css_names=["circles", "orb"])
    probe.install()
    assert len(scripts) == 2
    assert "#bg-layer" in scripts[1] and "#music-spin" in scripts[1]
    assert "createElement('style')" in scripts[1]


def test_no_css_variants_means_a_single_script():
    scripts = []
    PerfProbe(lambda js: scripts.append(js)).install()
    assert len(scripts) == 1


def test_orb_variant_is_the_sum_of_its_four_parts():
    from friday.perf_probe import PERF_CSS

    for part in ("spin", "sheen", "scale", "tipshadow"):
        assert PERF_CSS[part] in PERF_CSS["orb"]
    assert "animation: none" in PERF_CSS["spin"]
    assert "::after" in PERF_CSS["sheen"]
    assert "transform: none" in PERF_CSS["scale"]
    assert "box-shadow: none" in PERF_CSS["tipshadow"] and "#music-tooltip" in PERF_CSS["tipshadow"]


def test_probe_log_keeps_every_argument() -> None:
    # log("EVENT", name, "hasFocus=...") used to drop the third argument (19c-9 showed no hasFocus).
    js = (Path(__file__).resolve().parents[1] / "friday" / "ui" / "perf_probe.js").read_text(encoding="utf-8")
    assert "Array.prototype.join.call(arguments" in js
    assert "function log(kind, detail)" not in js
