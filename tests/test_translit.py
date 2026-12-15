from friday.translit import latin_to_cyrillic


def test_russian_text_is_unchanged():
    assert latin_to_cyrillic("Привет, как дела?") == "Привет, как дела?"


def test_digits_and_punctuation_are_unchanged():
    assert latin_to_cyrillic("Сейчас 12:30, ок!") == "Сейчас 12:30, ок!"


def test_empty_text():
    assert latin_to_cyrillic("") == ""


def test_dictionary_words():
    assert latin_to_cyrillic("Yandex Music") == "Яндекс Мьюзик"
    assert latin_to_cyrillic("Python") == "Пайтон"
    assert latin_to_cyrillic("GitHub") == "Гитхаб"
    assert latin_to_cyrillic("Windows") == "Виндоус"
    assert latin_to_cyrillic("YouTube") == "Ютуб"


def test_dictionary_ignores_case_but_keeps_first_capital():
    assert latin_to_cyrillic("python") == "пайтон"
    assert latin_to_cyrillic("Python") == "Пайтон"


def test_mixed_sentence():
    text = "Включи Python и Windows"
    assert latin_to_cyrillic(text) == "Включи Пайтон и Виндоус"


def test_fallback_digraphs():
    assert latin_to_cyrillic("chat") == "чат"
    assert latin_to_cyrillic("shop") == "шоп"


def test_fallback_single_letters():
    assert latin_to_cyrillic("box") == "бокс"


def test_fallback_keeps_first_capital():
    assert latin_to_cyrillic("Shop") == "Шоп"


def test_fallback_all_caps_stays_upper():
    assert latin_to_cyrillic("USB") == "УСБ"


def test_latin_inside_russian_text_keeps_the_rest():
    assert latin_to_cyrillic("Открой chat сейчас") == "Открой чат сейчас"


def test_dictionary_music_and_tech_terms():
    assert latin_to_cyrillic("Blink Cent Savage Seconds") == "Блинк Сент Сэвидж Секондс"
    assert latin_to_cyrillic("Nvidia GeForce Ryzen") == "Энвидиа Джифорс Райзен"


def test_common_software_and_tech_words():
    assert latin_to_cyrillic("Открой Edge и Chrome") == "Открой Эдж и Хром"
    assert latin_to_cyrillic("Bluetooth и WiFi") == "Блютуз и Вайфай"
    assert latin_to_cyrillic("Microsoft Office и Excel") == "Майкрософт Офис и Эксель"
    assert latin_to_cyrillic("Cloudflare и OpenRouter") == "Клаудфлэр и Опенраутер"


def test_trigraphs_and_double_letters():
    assert latin_to_cyrillic("match") == "матч"
    assert latin_to_cyrillic("sketch") == "скеч"
    assert latin_to_cyrillic("chill") == "чил"


def test_assistant_names_and_consonant_y_and_acronyms():
    assert latin_to_cyrillic("Friday и Jarvis") == "Фрайдэй и Джарвис"
    assert latin_to_cyrillic("copy boy") == "копи бой"
    assert latin_to_cyrillic("CSS") == "КСС"


def test_english_contractions_do_not_leave_raw_apostrophes():
    assert latin_to_cyrillic("It's Friday") == "Итс Фрайдэй"
    assert latin_to_cyrillic("Don't stop") == "Донт стоп"
    assert latin_to_cyrillic("Rock'n'Roll") == "Рок-н-Рол"
    assert latin_to_cyrillic("О'Хара") == "О'Хара"


def test_space_brands_dictionary():
    assert latin_to_cyrillic("SpaceX Dragon и Boeing Starliner") == "Спейс-икс Драгон и Боинг Старлинер"
