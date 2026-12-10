"""Build the voice command chain in one place, in a fixed order.

voice.py once lost the My Wave handler and no test noticed. Now the chain
is built by name: a missing or unknown handler is an error at startup.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from friday.play_handler import Handler, chain_handlers

# Earlier handlers win when two of them could answer the same phrase.
COMMAND_ORDER = (
    "memory",
    "screen",
    "weather",
    "wave_mood",
    "wave_card",
    "wave",
    "play",
    "artist",
    "windows",
    "launcher",
    "music",
)

# Concise Russian capability summary per handler for the LLM system prompt.
CAPABILITIES: dict[str, str] = {
    "memory": "запоминать, вспоминать и забывать факты о пользователе",
    "screen": "смотреть на экран компьютера и описывать, что на нём происходит",
    "weather": "узнавать текущую погоду, прогноз на несколько дней и давать сводку дня",
    "wave_mood": "включать Мою волну в Яндекс Музыке под настроение",
    "wave_card": "включать подборки волн в Яндекс Музыке",
    "wave": "включать Мою волну в Яндекс Музыке (умеет сама открывать закрытую Яндекс Музыку)",
    "play": "находить и включать конкретные треки в Яндекс Музыке",
    "artist": "находить и включать треки нужного исполнителя в Яндекс Музыке",
    "windows": "управлять громкостью, сворачивать окна, блокировать компьютер и открывать настройки",
    "launcher": "запускать разрешённые программы, открывать сайты и включать пользовательские сцены",
    "music": "управлять воспроизведением музыки (пауза, продолжение, следующий и предыдущий трек, что сейчас играет)",
}


def describe_capabilities(names: Iterable[str] = COMMAND_ORDER) -> tuple[str, ...]:
    """Return unique capability phrases in order for the given handler names."""
    seen: set[str] = set()
    items: list[str] = []
    for name in names:
        text = CAPABILITIES.get(name)
        if not text or text in seen:
            continue
        seen.add(text)
        items.append(text)
    return tuple(items)


def build_command_chain(handlers: Mapping[str, Handler]) -> Handler:
    missing = [name for name in COMMAND_ORDER if name not in handlers]
    unknown = [name for name in handlers if name not in COMMAND_ORDER]
    if missing or unknown:
        raise ValueError(
            f"command chain mismatch: missing={missing}, unknown={unknown}"
        )
    return chain_handlers(*(handlers[name] for name in COMMAND_ORDER))