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

# ---------------------------------------------------------------------------
# Hardened cases: compound numbers, relative deltas, false-positive vetoes
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text, percent",
    [
        ("громкость пять", 5),
        ("громкость пятнадцать", 15),
        ("громкость двадцать пять", 25),
        ("поставь звук на семьдесят два процента", 72),
        ("сделай громкость на тридцать один", 31),
        ("громкость 25", 25),
    ],
)
def test_compound_and_single_digit_volume_set(text, percent):
    assert parse_windows_command(text) == WindowsCommandRequest(SET, percent=percent)


@pytest.mark.parametrize(
    "text",
    [
        "громкость сто десять",
        "громкость двести",
        "громкость сто пять",
    ],
)
def test_out_of_range_word_numbers_are_rejected(text):
    assert parse_windows_command(text) is None


@pytest.mark.parametrize(
    "text, expected",
    [
        ("прибавь громкость на 15", WindowsCommandRequest(UP, percent=15)),
        ("увеличь звук на двадцать процентов", WindowsCommandRequest(UP, percent=20)),
        ("сделай громче на 10", WindowsCommandRequest(UP, percent=10)),
        ("на 15 громче", WindowsCommandRequest(UP, percent=15)),
        ("убавь громкость на 10", WindowsCommandRequest(DOWN, percent=10)),
        ("уменьши звук на пять процентов", WindowsCommandRequest(DOWN, percent=5)),
        ("сделай на 25 тише", WindowsCommandRequest(DOWN, percent=25)),
        ("прибавь громкость на компьютере", WindowsCommandRequest(UP)),
    ],
)
def test_relative_volume_delta_commands(text, expected):
    assert parse_windows_command(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "прибавь громкость на 0",
        "прибавь громкость на 150",
        "убавь громкость на -10",
        "убавь громкость на минус десять",
    ],
)
def test_invalid_relative_volume_deltas_are_rejected(text):
    assert parse_windows_command(text) is None


@pytest.mark.parametrize(
    "text",
    [
        "заблокируй рекламу",
        "заблокируй сайт",
        "заблокируй этот номер",
        "блокировка рекламы",
        "почему у меня выключился звук",
        "у меня выключился звук?",
        "у тебя включен звук?",
        "зачем ты убавила громкость",
        "какой сейчас уровень громкости 50?",
        "громкость 50 на видео в ютубе",
        "убери все лишние сообщения",
        "спрячь все файлы",
        "открой настройки Яндекс Музыки",
        "покажи настройки этого сайта",
        "открой настройки браузера",
    ],
)
def test_questions_past_tense_and_unsafe_short_phrases_are_rejected(text):
    assert parse_windows_command(text) is None


@pytest.mark.parametrize(
    "text, expected",
    [
        ("выключу звук", WindowsCommandRequest(MUTE)),
        ("включу звук", WindowsCommandRequest(UNMUTE)),
        ("заблокирую компьютер", WindowsCommandRequest(LOCK)),
        ("открою настройки", WindowsCommandRequest(OPEN_SETTINGS)),
        ("прибавлю громкость", WindowsCommandRequest(UP)),
        ("убавлю громкость на 10", WindowsCommandRequest(DOWN, percent=10)),
        ("сверну все окна", WindowsCommandRequest(MINIMIZE_ALL)),
    ],
)
def test_whisper_first_person_slips_are_recognized(text, expected):
    assert parse_windows_command(text) == expected


@pytest.mark.parametrize(
    "text, expected",
    [
        ("подними громкость на 15", WindowsCommandRequest(UP, percent=15)),
        ("опусти громкость на 10", WindowsCommandRequest(DOWN, percent=10)),
        ("сбавь звук", WindowsCommandRequest(DOWN)),
        ("приглуши звук", WindowsCommandRequest(DOWN)),
        ("сделай чуть потише", WindowsCommandRequest(DOWN)),
        ("немного погромче", WindowsCommandRequest(UP)),
        ("громкость на максимум", WindowsCommandRequest(SET, percent=100)),
        ("звук на половину", WindowsCommandRequest(SET, percent=50)),
        ("громкость на минимум", WindowsCommandRequest(SET, percent=0)),
        ("без звука", WindowsCommandRequest(MUTE)),
        ("выключай звук", WindowsCommandRequest(MUTE)),
        ("включай звук", WindowsCommandRequest(UNMUTE)),
    ],
)
def test_natural_russian_volume_phrases_and_edge_verbs(text, expected):
    assert parse_windows_command(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "включи фильм без звука",
        "почему громкость на максимуме?",
    ],
)
def test_natural_volume_edge_non_commands_stay_none(text):
    assert parse_windows_command(text) is None
