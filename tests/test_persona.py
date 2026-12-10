from __future__ import annotations

from datetime import datetime, timedelta, timezone

from friday.persona import build_system_prompt, format_now_context


def test_prompt_uses_given_address():
    assert "шеф" in build_system_prompt("шеф")


def test_prompt_defaults_to_boss():
    assert "босс" in build_system_prompt()


def test_prompt_requires_feminine_gender():
    assert "женском роде" in build_system_prompt()


def test_prompt_uses_informal_address():
    assert "на «ты»" in build_system_prompt()


def test_prompt_forbids_fake_abilities():
    assert "Не обещай умений" in build_system_prompt()


def test_prompt_prefers_concise_digits_for_display():
    assert "кратко цифрами" in build_system_prompt()


def test_prompt_lists_real_capabilities_from_registry():
    prompt = build_system_prompt()
    assert "смотреть на экран" in prompt
    assert "погоду" in prompt
    assert "Яндекс Музыке" in prompt
    assert "запоминать" in prompt
    assert "только разговаривать" not in prompt


def test_prompt_supports_empty_capabilities_for_text_chat():
    prompt = build_system_prompt(capabilities=())
    assert "в этом текстовом режиме" in prompt.lower()
    assert "смотреть на экран" not in prompt


def test_prompt_uses_custom_capabilities_subset():
    prompt = build_system_prompt(capabilities=("управлять таймером",))
    assert "управлять таймером" in prompt
    assert "Яндекс Музыке" not in prompt


def test_format_now_context_uses_russian_weekday_month_and_offset():
    tz = timezone(timedelta(hours=3))
    dt = datetime(2026, 12, 9, 14, 5, tzinfo=tz)
    text = format_now_context(dt)
    assert "среда, 9 декабря 2026 года, 14:05" in text
    assert "UTC+03:00" in text


def test_prompt_includes_saved_cities_when_present():
    prompt = build_system_prompt(saved_cities=("Москва", "Минск"))
    assert "Сохранённые города" in prompt
    assert "Москва, Минск" in prompt


def test_prompt_omits_saved_cities_when_empty():
    prompt = build_system_prompt(saved_cities=())
    assert "Сохранённые города" not in prompt


def test_prompt_requires_spoken_tool_confirmation():
    prompt = build_system_prompt()
    assert "подтверди результат" in prompt.lower()
    assert "яндекс музык" in prompt.lower()


def test_prompt_encourages_using_available_tools_instead_of_refusal():
    prompt = build_system_prompt()
    assert "windows_control" in prompt
    assert "open_app_or_scene" in prompt
    assert "вместо отказа" in prompt


def test_prompt_includes_custom_launcher_hint_when_present():
    hint = "Пользовательские сцены: работа (фразы: за работу)."
    prompt = build_system_prompt(custom_launcher_hint=hint)
    assert hint in prompt
    assert "Пользовательские сцены" not in build_system_prompt(custom_launcher_hint="")

