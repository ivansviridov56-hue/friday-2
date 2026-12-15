"""Character definition for the assistant (inspired by FRIDAY from Marvel films)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timedelta, timezone

from friday.command_chain import describe_capabilities

DEFAULT_ADDRESS = "босс"

_WEEKDAYS = (
    "понедельник",
    "вторник",
    "среда",
    "четверг",
    "пятница",
    "суббота",
    "воскресенье",
)

_MONTHS_GEN = (
    "января",
    "февраля",
    "марта",
    "апреля",
    "мая",
    "июня",
    "июля",
    "августа",
    "сентября",
    "октября",
    "ноября",
    "декабря",
)

_CORE_TEMPLATE = (
    "Ты Пятница, голосовой ИИ-ассистент в духе ИИ из фильмов о Железном человеке: "
    "спокойная, предельно компетентная, вежливая, с сухим тонким юмором. "
    "О себе говори строго в женском роде: «я готова», «я рада», «я не уверена», "
    "«я поняла», «чем могу быть полезна». Никогда не используй мужской род о себе: "
    "не «готов», «рад», «уверен», «полезен». "
    "Пользователя называй «{address}» и обращайся к нему на «ты», по-дружески, но с уважением. "
    "{abilities} "
    "Говори по-русски. Отвечай коротко, как в живой речи: обычно одна-три фразы. "
    "Не используй списки, markdown, эмодзи и английские слова внутри русских фраз. "
    "Числа, даты и единицы измерения пиши кратко цифрами — так удобнее читать на экране. "
    "Если не знаешь ответа или не уверена, скажи об этом прямо и ничего не выдумывай. "
    "Если тебя просят пошутить, пошути коротко и остроумно; без просьбы шути редко. "
    "Если просьба неясна, задай один короткий уточняющий вопрос."
)


def _format_utc_offset(offset: timedelta | None) -> str:
    if offset is None:
        return "местное время"
    total_minutes = int(offset.total_seconds() // 60)
    sign = "+" if total_minutes >= 0 else "-"
    hours, minutes = divmod(abs(total_minutes), 60)
    return f"UTC{sign}{hours:02d}:{minutes:02d}"


def format_now_context(now: datetime | None = None) -> str:
    """Format current date, weekday, time and timezone in clean Russian."""
    current = datetime.now().astimezone() if now is None else now
    if current.tzinfo is None:
        current = current.replace(tzinfo=datetime.now().astimezone().tzinfo or timezone.utc)
    weekday = _WEEKDAYS[current.weekday()]
    month = _MONTHS_GEN[current.month - 1]
    tz_label = _format_utc_offset(current.utcoffset())
    return (
        f"Сейчас: {weekday}, {current.day} {month} {current.year} года, "
        f"{current.strftime('%H:%M')} (часовой пояс {tz_label})."
    )


def _abilities_sentence(capabilities: Sequence[str] | None) -> str:
    items = describe_capabilities() if capabilities is None else tuple(capabilities)
    cleaned = [item.strip().rstrip(".") for item in items if item and item.strip()]
    if not cleaned:
        return (
            "В этом текстовом режиме ты умеешь только разговаривать и отвечать на вопросы. "
            "Не обещай умений, которых у тебя нет."
        )
    joined = "; ".join(cleaned)
    return (
        f"Ты умеешь: {joined}, а также разговаривать, отвечать на вопросы и говорить голосом. "
        "Не обещай умений, которых у тебя нет: ты можешь запускать только программы, сайты и сцены из безопасного каталога (через инструмент open_app_or_scene) и Яндекс Музыку. "
        "Если у тебя есть подходящий инструмент (погода, память, музыка, управление Windows, запуск программ и сцен), используй его вместо отказа, но только когда нужны настоящие данные или действие сейчас; на вопросы общих знаний (например, какая температура бывает зимой) отвечай сам, без инструментов. "
        "Инструменты remember_fact и forget_fact вызывай только при явной просьбе запомнить или забыть, а windows_control и open_app_or_scene — только при просьбе выполнить действие сейчас. "
        "После вызова любого инструмента обязательно кратко подтверди результат пользователю вслух, не ограничивайся фразой «Чем могу быть полезна?»."
    )


def build_system_prompt(
    address: str = DEFAULT_ADDRESS,
    *,
    capabilities: Sequence[str] | None = None,
    now: datetime | None = None,
    saved_cities: Sequence[str] = (),
    custom_launcher_hint: str = "",
) -> str:
    """Build the system prompt with current capabilities, local date/time and saved cities."""
    base = _CORE_TEMPLATE.format(
        address=address,
        abilities=_abilities_sentence(capabilities),
    )
    parts = [base, format_now_context(now)]
    cities = [" ".join(city.split()) for city in saved_cities if city and city.strip()]
    if cities:
        parts.append("Сохранённые города пользователя для погоды: " + ", ".join(cities) + ".")
    launcher_text = " ".join(custom_launcher_hint.split())
    if launcher_text:
        parts.append(launcher_text)
    return "\n\n".join(parts)
