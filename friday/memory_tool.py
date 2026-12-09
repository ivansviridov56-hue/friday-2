"""Memory tools exposing explicit remember/forget actions to the LLM."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from friday.llm_tools import ToolSpec
from friday.memory_handler import Store
from friday.memory_store import AddStatus, normalize

log = logging.getLogger(__name__)

_ADD_ANSWERS = {
    AddStatus.ADDED: "Факт сохранён в долговременную память. Кратко подтверди пользователю вслух, что запомнила.",
    AddStatus.DUPLICATE: "Этот факт уже есть в памяти. Кратко скажи пользователю, что уже помнишь это.",
    AddStatus.EMPTY: "Что именно запомнить?",
    AddStatus.TOO_LONG: "Слишком длинно, скажи покороче.",
    AddStatus.FULL: "Память заполнена. Сначала попроси что-нибудь забыть.",
}
_GENERIC_QUERIES = frozenset({"все", "это", "этом", "этого", "то", "того"})


def make_memory_tools(
    store: Store,
    *,
    on_forgotten: Callable[[], None] | None = None,
) -> tuple[ToolSpec, ToolSpec]:
    """Create `remember_fact` and `forget_fact` tools backed by MemoryStore."""

    def remember(args: dict[str, Any]) -> str:
        fact = " ".join(str(args.get("fact") or "").split())
        if not fact:
            return "Что именно запомнить?"
        try:
            status = store.add(fact)
        except Exception as exc:
            log.warning("memory_tool add failed: %s", type(exc).__name__)
            return "Что-то пошло не так с памятью."
        return _ADD_ANSWERS.get(status, "Что-то пошло не так с памятью.")

    def forget(args: dict[str, Any]) -> str:
        query = " ".join(str(args.get("query") or "").split())
        key = normalize(query)
        if len(key) < 3 or key in _GENERIC_QUERIES:
            return "Уточни, что именно забыть."
        try:
            removed = store.forget(query)
        except Exception as exc:
            log.warning("memory_tool forget failed: %s", type(exc).__name__)
            return "Что-то пошло не так с памятью."
        if not removed:
            return "Не нашла такого в памяти."
        if on_forgotten is not None:
            try:
                on_forgotten()
            except Exception:
                log.warning("memory_tool on_forgotten failed")
        if len(removed) > 3:
            return f"Удалено фактов из памяти: {len(removed)}. Кратко подтверди пользователю вслух."
        return "Удалено из памяти: " + "; ".join(removed) + ". Кратко подтверди пользователю вслух, что забыла."

    remember_spec = ToolSpec(
        name="remember_fact",
        description=(
            "Save a personal fact about the user to long-term memory. "
            "Call ONLY when the user explicitly asks to remember, save, or write down a fact."
        ),
        parameters={
            "type": "object",
            "properties": {
                "fact": {
                    "type": "string",
                    "description": "Short Russian statement to remember (e.g. 'Кот пользователя зовут Барсик').",
                },
            },
            "required": ["fact"],
        },
        handler=remember,
    )

    forget_spec = ToolSpec(
        name="forget_fact",
        description=(
            "Delete matching facts from long-term memory. "
            "Call ONLY when the user explicitly asks to forget or remove something from memory."
        ),
        parameters={
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Keywords from the fact to forget (at least 3 letters, never 'все').",
                },
            },
            "required": ["query"],
        },
        handler=forget,
    )
    return remember_spec, forget_spec
