import pytest

from friday.windows_commands import (
    WindowsCommand,
    WindowsCommandRequest,
    parse_windows_command,
)

UP = WindowsCommand.VOLUME_UP
DOWN = WindowsCommand.VOLUME_DOWN
SET = WindowsCommand.VOLUME_SET
MUTE = WindowsCommand.VOLUME_MUTE
UNMUTE = WindowsCommand.VOLUME_UNMUTE
MINIMIZE_ALL = WindowsCommand.MINIMIZE_ALL
LOCK = WindowsCommand.LOCK
OPEN_SETTINGS = WindowsCommand.OPEN_SETTINGS

@pytest.mark.parametrize(
    "text, expected",
    [
        ("Пятница, сделай громче", WindowsCommandRequest(UP)),
        ("громче", WindowsCommandRequest(UP)),
        ("прибавь громкость", WindowsCommandRequest(UP)),
        ("увеличь звук", WindowsCommandRequest(UP)),
        ("громкость выше", WindowsCommandRequest(UP)),
        ("сделай тише", WindowsCommandRequest(DOWN)),
        ("тише", WindowsCommandRequest(DOWN)),
        ("сделай звук тише", WindowsCommandRequest(DOWN)),
        ("убавь громкость", WindowsCommandRequest(DOWN)),
        ("уменьши звук", WindowsCommandRequest(DOWN)),
        ("громкость ниже", WindowsCommandRequest(DOWN)),
    ],
)
def test_volume_up_down_commands(text, expected):
    assert parse_windows_command(text) == expected

@pytest.mark.parametrize(
    "text",
    [
        "сделай рассказ громче и интереснее",
        "говори тише, пожалуйста, когда я работаю",
        "сделай текст громче по смыслу",
    ],
)
def test_long_phrases_without_volume_word_are_not_commands(text):
    assert parse_windows_command(text) is None

@pytest.mark.parametrize(
    "text, percent",
    [
        ("громкость 30", 30),
        ("поставь громкость на 30 процентов", 30),
        ("сделай звук 50", 50),
        ("звук на сто процентов", 100),
        ("громкость ноль", 0),
        ("звук двадцать", 20),
        ("пятница, пожалуйста, громкость семьдесят", 70),
    ],
)
def test_volume_set_commands(text, percent):
    assert parse_windows_command(text) == WindowsCommandRequest(SET, percent=percent)

@pytest.mark.parametrize(
    "text",
    [
        "громкость 101",
        "звук 500",
        "громкость минус десять",
        "громкость -10",
        "громкость минус 20",
        "поставь на тридцать",
        "сделай 50",
    ],
)
def test_invalid_or_ambiguous_volume_set_is_not_a_command(text):
    assert parse_windows_command(text) is None

@pytest.mark.parametrize(
    "text, expected",
    [
        ("выключи звук", WindowsCommandRequest(MUTE)),
        ("отключи громкость", WindowsCommandRequest(MUTE)),
        ("заглуши звук", WindowsCommandRequest(MUTE)),
        ("замьютить звук", WindowsCommandRequest(MUTE)),
        ("включи звук", WindowsCommandRequest(UNMUTE)),
        ("верни звук", WindowsCommandRequest(UNMUTE)),
        ("размьютить звук", WindowsCommandRequest(UNMUTE)),
    ],
)
def test_volume_mute_commands(text, expected):
    assert parse_windows_command(text) == expected

@pytest.mark.parametrize(
    "text",
    [
        "сверни все окна",
        "сверни всё",
        "спрячь все окошки",
        "убери все окна",
    ],
)
def test_minimize_all_commands(text):
    assert parse_windows_command(text) == WindowsCommandRequest(MINIMIZE_ALL)

@pytest.mark.parametrize(
    "text",
    [
        "заблокируй компьютер",
        "заблокируй пк",
        "заблокируй экран",
        "заблокируй windows",
        "пятница заблокируй",
    ],
)
def test_lock_commands(text):
    assert parse_windows_command(text) == WindowsCommandRequest(LOCK)

@pytest.mark.parametrize(
    "text",
    [
        "открой настройки",
        "покажи параметры",
        "запусти настройки windows",
        "открой параметры виндовс",
    ],
)
def test_open_settings_commands(text):
    assert parse_windows_command(text) == WindowsCommandRequest(OPEN_SETTINGS)

@pytest.mark.parametrize(
    "text",
    [
        "",
        "   ",
        "привет как дела",
        "расскажи про настройки windows",
        "что такое громкость",
        "включи музыку",
        "выключи музыку",
        "открой браузер",
        "запусти блокнот",
        "сверни задачу в проекте",
        "заблокируй пользователя в чате",
    ],
)
def test_ordinary_speech_is_not_a_windows_command(text):
    assert parse_windows_command(text) is None

def test_volume_set_wins_over_volume_up_when_both_match():
    assert parse_windows_command("прибавь громкость до 40") == WindowsCommandRequest(
        SET,
        percent=40,
    )

def test_unmute_wins_over_generic_enable_volume_phrase():
    assert parse_windows_command("включи звук") == WindowsCommandRequest(UNMUTE)