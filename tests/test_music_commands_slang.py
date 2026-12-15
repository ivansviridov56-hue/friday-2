import pytest

from friday.music_commands import MusicCommand, parse_music_command


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Вруби музыку", MusicCommand.PLAY),
        ("Врубай музыку", MusicCommand.PLAY),
        ("Вруби, пожалуйста, музыку", MusicCommand.PLAY),
        ("Выруби музыку", MusicCommand.PAUSE),
        ("Вырубай музыку", MusicCommand.PAUSE),
        ("Вруби свет", None),
        ("Врубель написал картину", None),
    ],
)
def test_slang_music_commands(text: str, expected: MusicCommand | None) -> None:
    assert parse_music_command(text) == expected
