"""The music circle code lives in music_orb.js; app.js only forwards to it (stage 19e)."""

from pathlib import Path

UI = Path(__file__).resolve().parent.parent / "friday" / "ui"
APP = (UI / "app.js").read_text(encoding="utf-8")
ORB = (UI / "music_orb.js").read_text(encoding="utf-8")
HTML = (UI / "index.html").read_text(encoding="utf-8")


def test_orb_script_loads_before_app_script():
    assert 'src="music_orb.js"' in HTML
    assert HTML.index('src="music_orb.js"') < HTML.index('src="app.js"')


def test_orb_file_stays_small():
    assert len(ORB.splitlines()) <= 300


def test_app_forwards_the_bridge_methods_to_the_orb():
    for call in (
        "window.fridayOrb.setCover(image)",
        "window.fridayOrb.setOrbTrack(title, artist)",
        "window.fridayOrb.setMusicPlaying(playing)",
    ):
        assert call in APP


def test_orb_code_is_not_duplicated_in_app_js():
    for name in ("positionOrbTooltip", "primeOrbTooltip", "swapCoverSmooth", "setupMusicOrb"):
        assert name in ORB
        assert name not in APP


def test_orb_exposes_the_three_methods():
    assert "window.fridayOrb = {" in ORB
    for method in ("setCover(image)", "setOrbTrack(title, artist)", "setMusicPlaying(playing)"):
        assert method in ORB
