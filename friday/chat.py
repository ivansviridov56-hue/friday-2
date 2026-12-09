"""Console chat to try the assistant's brain (and voice) by hand."""

from __future__ import annotations

import argparse
import logging

from friday.history import ConversationHistory
from friday.llm import AllProvidersFailed, LLMClient
from friday.persona import build_system_prompt


def build_chat_messages(
    history: ConversationHistory,
    user_text: str,
) -> list[dict[str, str]]:
    """Build fresh system prompt (with current time, text-only abilities) + history."""
    prompt = build_system_prompt(capabilities=())
    return [{"role": "system", "content": prompt}, *history.messages_with(user_text)]


def main(argv=None) -> None:
    from dotenv import load_dotenv

    parser = argparse.ArgumentParser()
    parser.add_argument("--voice", action="store_true", help="speak the answers aloud")
    parser.add_argument("--debug", action="store_true", help="show timing logs")
    args = parser.parse_args(argv)

    load_dotenv()
    logging.basicConfig(level=logging.INFO if args.debug else logging.WARNING)
    speak = None
    if args.voice:
        from friday.audio import PygamePlayer
        from friday.tts import speak_text

        player = PygamePlayer()
        speak = lambda text: speak_text(text, player.play)

    client = LLMClient()
    history = ConversationHistory()
    print("Пятница на связи. Пустая строка: выход.")
    while True:
        try:
            line = input("Вы: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not line:
            break
        messages = build_chat_messages(history, line)
        try:
            reply = client.ask(messages)
        except AllProvidersFailed as exc:
            print(f"[все провайдеры недоступны: {exc}]")
            continue
        history.add_exchange(line, reply.text)
        print(f"Пятница [{reply.provider}, {reply.latency_ms} мс]: {reply.text}")
        if speak:
            speak(reply.text)


if __name__ == "__main__":
    main()
