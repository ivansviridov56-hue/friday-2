"""A name imported twice in island_quick.py silently hides the first one (found in 44c-3:
the answer text used the player column's margins and was cut off at the right)."""

from __future__ import annotations

import ast
from pathlib import Path

SOURCE = Path(__file__).resolve().parent.parent / "friday" / "island_quick.py"


def test_no_name_is_imported_twice() -> None:
    seen: dict[str, str] = {}
    for node in ast.walk(ast.parse(SOURCE.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom):
            for alias in node.names:
                name = alias.asname or alias.name
                assert name not in seen, f"{name}: {seen[name]} and {node.module}"
                seen[name] = str(node.module)


def test_the_answer_and_the_player_use_their_own_margins() -> None:
    text = SOURCE.read_text(encoding="utf-8")
    assert "def textLeft(self) -> int:  # noqa: N802\n        return TEXT_LEFT" in text
    assert "def textColumnLeft(self) -> int:  # noqa: N802\n        return COLUMN_LEFT" in text
