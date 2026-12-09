"""Short-term conversation memory: the last few user/assistant exchanges."""

from __future__ import annotations

from collections import deque

DEFAULT_MAX_EXCHANGES = 8
DEFAULT_MAX_CHARS = 6000

Message = dict[str, str]


class ConversationHistory:
    def __init__(
        self,
        max_exchanges: int = DEFAULT_MAX_EXCHANGES,
        max_chars: int | None = DEFAULT_MAX_CHARS,
    ) -> None:
        if max_exchanges < 1:
            raise ValueError("max_exchanges must be at least 1")
        if max_chars is not None and max_chars < 1:
            raise ValueError("max_chars must be positive or None")
        self._exchanges: deque[tuple[str, str]] = deque(maxlen=max_exchanges)
        self._max_chars = max_chars

    def __len__(self) -> int:
        return len(self._exchanges)

    def add_exchange(self, user_text: str, assistant_text: str) -> None:
        """Remember a finished exchange (call only after a successful reply)."""
        self._exchanges.append((user_text, assistant_text))
        self._trim_to_char_budget()

    def _trim_to_char_budget(self) -> None:
        if self._max_chars is None:
            return
        total = sum(len(u) + len(a) for u, a in self._exchanges)
        while len(self._exchanges) > 1 and total > self._max_chars:
            user, assistant = self._exchanges.popleft()
            total -= len(user) + len(assistant)

    def messages_with(self, user_text: str) -> list[Message]:
        """History plus the new user message, ready to send to the LLM."""
        messages: list[Message] = []
        for user, assistant in self._exchanges:
            messages.append({"role": "user", "content": user})
            messages.append({"role": "assistant", "content": assistant})
        messages.append({"role": "user", "content": user_text})
        return messages

    def clear(self) -> None:
        self._exchanges.clear()
