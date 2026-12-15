"""Turn Latin words into Cyrillic so the Russian Silero voice can read them."""

from __future__ import annotations

import re

_LATIN_WORD = re.compile(r"[A-Za-z]+")
_LATIN_CONTRACTION = re.compile(
    r"(?<=[A-Za-z])['’](?=(?:s|t|m|d|re|ve|ll)\b)",
    re.IGNORECASE,
)
_ROCK_N_ROLL = re.compile(r"(?<=[A-Za-z])['’]n['’](?=[A-Za-z])", re.IGNORECASE)

# Common names, brands, artists and IT words with a hand-picked spelling (lowercase keys).
_DICTIONARY = {
    "yandex": "яндекс",
    "music": "мьюзик",
    "python": "пайтон",
    "github": "гитхаб",
    "windows": "виндоус",
    "youtube": "ютуб",
    "blink": "блинк",
    "cent": "сент",
    "savage": "сэвидж",
    "seconds": "секондс",
    "second": "секонд",
    "nvidia": "энвидиа",
    "geforce": "джифорс",
    "ryzen": "райзен",
    "intel": "интел",
    "core": "кор",
    "linux": "линукс",
    "ubuntu": "убунту",
    "debian": "дебиан",
    "macos": "мак-ос",
    "android": "андроид",
    "iphone": "айфон",
    "apple": "эппл",
    "google": "гугл",
    "chrome": "хром",
    "telegram": "телеграм",
    "discord": "дискорд",
    "spotify": "спотифай",
    "steam": "стим",
    "claude": "клод",
    "gemini": "джемини",
    "llama": "лама",
    "mistral": "мистраль",
    "spacex": "спейс-икс",
    "boeing": "боинг",
    "silero": "силеро",
    "whisper": "виспер",
    "covid": "ковид",
    "rock": "рок",
    "star": "стар",
    "love": "лав",
    "green": "грин",
    "day": "дэй",
    "night": "найт",
    "black": "блэк",
    "white": "уайт",
    "blue": "блю",
    "red": "ред",
    "ti": "ти-ай",
    "microsoft": "майкрософт",
    "edge": "эдж",
    "browser": "браузер",
    "firefox": "файрфокс",
    "online": "онлайн",
    "offline": "офлайн",
    "update": "апдейт",
    "openrouter": "опенраутер",
    "cloudflare": "клаудфлэр",
    "openai": "опен-эй-ай",
    "deepseek": "дипсик",
    "qwen": "квен",
    "groq": "грок",
    "whatsapp": "вотсап",
    "viber": "вайбер",
    "zoom": "зум",
    "twitch": "твич",
    "reddit": "реддит",
    "tiktok": "тикток",
    "bluetooth": "блютуз",
    "wifi": "вайфай",
    "voice": "войс",
    "audio": "аудио",
    "video": "видео",
    "sound": "саунд",
    "play": "плэй",
    "pause": "пауза",
    "next": "некст",
    "stop": "стоп",
    "mode": "мод",
    "game": "гейм",
    "time": "тайм",
    "code": "код",
    "file": "файл",
    "email": "имейл",
    "gmail": "джимэйл",
    "office": "офис",
    "word": "ворд",
    "excel": "эксель",
    "powerpoint": "пауэрпоинт",
    "photoshop": "фотошоп",
    "settings": "сеттингс",
    "match": "матч",
    "patch": "патч",
    "friday": "фрайдэй",
    "jarvis": "джарвис",
    "powershell": "пауэршелл",
    "sorry": "сорри",
    "hello": "хэллоу",
    "okay": "окэй",
    "ok": "ок",
    "key": "ки",
    "keyboard": "киборд",
    "mouse": "маус",
    "house": "хаус",
    "phone": "фон",
    "server": "сервер",
    "client": "клиент",
    "system": "систем",
    "error": "эррор",
    "build": "билд",
    "stage": "стэйдж",
    "merge": "мёрдж",
    "nice": "найс",
    "cool": "кул",
    "school": "скул",
    "schedule": "скедьюл",
    "watch": "вотч",
    "light": "лайт",
    "right": "райт",
    "high": "хай",
    "what": "вот",
    "why": "уай",
    "where": "уэр",
    "when": "уэн",
    "who": "ху",
    "ipad": "айпэд",
    "macbook": "макбук",
    "airpods": "эйрподс",
    "samsung": "самсунг",
    "xiaomi": "сяоми",
    "lenovo": "леново",
    "asus": "асус",
    "acer": "эйсер",
    "radeon": "радеон",
    "chatgpt": "чат-джи-пи-ти",
    "cursor": "курсор",
    "vscode": "ви-эс-код",
    "docker": "докер",
    "git": "гит",
    "notion": "ноушн",
    "figma": "фигма",
    "its": "итс",
    "dont": "донт",
    "cant": "кант",
    "wont": "вонт",
    "whats": "вотс",
    "thats": "зэтс",
    "im": "айм",
    "youre": "юр",
}

# Longer pairs first, so "sh" wins over "s" + "h".
_TRIGRAPHS = {
    "tch": "ч",
    "igh": "ай",
    "sch": "ш",
}

_DIGRAPHS = {
    "sh": "ш",
    "ch": "ч",
    "zh": "ж",
    "kh": "х",
    "ph": "ф",
    "wh": "в",
    "ts": "ц",
    "ck": "к",
    "th": "з",
    "qu": "кв",
    "ng": "нг",
    "oo": "у",
    "ee": "и",
    "ea": "и",
    "ey": "эй",
    "ay": "эй",
    "oy": "ой",
    "ou": "ау",
    "au": "ау",
    "bb": "б",
    "dd": "д",
    "ff": "ф",
    "gg": "г",
    "ll": "л",
    "mm": "м",
    "nn": "н",
    "pp": "п",
    "rr": "р",
    "ss": "с",
    "tt": "т",
    "zz": "з",
}

_LETTERS = {
    "a": "а",
    "b": "б",
    "c": "к",
    "d": "д",
    "e": "е",
    "f": "ф",
    "g": "г",
    "h": "х",
    "i": "и",
    "j": "дж",
    "k": "к",
    "l": "л",
    "m": "м",
    "n": "н",
    "o": "о",
    "p": "п",
    "q": "к",
    "r": "р",
    "s": "с",
    "t": "т",
    "u": "у",
    "v": "в",
    "w": "в",
    "x": "кс",
    "y": "й",
    "z": "з",
}


_VOWELS = frozenset("aeiouy")


def _spell(word: str, *, collapse_doubles: bool = True) -> str:
    """Letter-by-letter fallback for a lowercase Latin word."""
    result: list[str] = []
    i = 0
    while i < len(word):
        tri = word[i : i + 3]
        if tri in _TRIGRAPHS:
            result.append(_TRIGRAPHS[tri])
            i += 3
            continue
        pair = word[i : i + 2]
        if pair in _DIGRAPHS and (collapse_doubles or pair[0] != pair[1]):
            result.append(_DIGRAPHS[pair])
            i += 2
            continue
        ch = word[i]
        if ch == "y" and i > 0 and word[i - 1] not in _VOWELS:
            result.append("и")
        else:
            result.append(_LETTERS[ch])
        i += 1
    return "".join(result)


def _apply_case(original: str, cyrillic: str) -> str:
    if len(original) > 1 and original.isupper():
        return cyrillic.upper()
    if original[0].isupper():
        return cyrillic.capitalize()
    return cyrillic


def _convert_word(match: re.Match[str]) -> str:
    original = match.group(0)
    lower = original.lower()
    is_caps = len(original) > 1 and original.isupper()
    cyrillic = _DICTIONARY.get(lower) or _spell(lower, collapse_doubles=not is_caps)
    return _apply_case(original, cyrillic)


def latin_to_cyrillic(text: str) -> str:
    """Replace every Latin word in the text; everything else stays as it is."""
    cleaned = _ROCK_N_ROLL.sub("-н-", text)
    cleaned = _LATIN_CONTRACTION.sub("", cleaned)
    return _LATIN_WORD.sub(_convert_word, cleaned)
