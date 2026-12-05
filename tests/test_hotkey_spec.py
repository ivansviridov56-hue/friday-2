import pytest

from friday.hotkey_spec import hotkey_label, normalize_hotkey


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("ctrl+alt+f", "ctrl+alt+f"),
        ("Alt+Ctrl+F", "ctrl+alt+f"),
        ("  win + shift + F5 ", "shift+win+f5"),
        ("ctrl+space", "ctrl+space"),
        ("CTRL+ALT+DOWN", "ctrl+alt+down"),
        ("ctrl+1", "ctrl+1"),
        ("ctrl+ctrl+a", "ctrl+a"),
        ("Ctrl+`", "ctrl+`"),
        ("alt+ctrl+/", "ctrl+alt+/"),
        ("ctrl+-", "ctrl+-"),
        ("ctrl+\\", "ctrl+\\"),
    ],
)
def test_valid_combinations_are_made_canonical(raw, expected):
    assert normalize_hotkey(raw) == expected


def test_empty_text_means_no_hotkey():
    assert normalize_hotkey("") == ""
    assert normalize_hotkey("   ") == ""


@pytest.mark.parametrize(
    "raw",
    [
        "f",  # no modifier: would steal the key from every program
        "ctrl",  # only a modifier
        "ctrl+alt",  # only modifiers
        "ctrl+a+b",  # two main keys
        "ctrl+é",  # key we do not know
        "ctrl+``",  # two characters
        "ctrl++",  # the plus sign itself is not supported
        "ctrl+",  # missing key
        "ctrl+f25",  # out of range
        "+a",
        "ctrl+alt+f;rm",
    ],
)
def test_bad_combinations_are_rejected(raw):
    assert normalize_hotkey(raw) is None


@pytest.mark.parametrize("raw", [None, 5, ["ctrl+a"], True])
def test_non_text_is_rejected(raw):
    assert normalize_hotkey(raw) is None


def test_label_is_readable():
    assert hotkey_label("ctrl+alt+f") == "Ctrl+Alt+F"
    assert hotkey_label("shift+win+f5") == "Shift+Win+F5"
    assert hotkey_label("ctrl+space") == "Ctrl+Space"
    assert hotkey_label("ctrl+`") == "Ctrl+`"
    assert hotkey_label("") == ""
