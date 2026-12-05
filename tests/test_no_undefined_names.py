"""A name used in a module but defined nowhere in it is a NameError waiting to happen.

The island process is only started for real on Windows, so a leftover name (for example
after removing an import) is not seen by the other tests. This check is a cheap guard:
it is not scope-aware, it only catches names that exist nowhere in the module.
"""

from __future__ import annotations

import ast
import builtins
from pathlib import Path

import pytest

FRIDAY = Path(__file__).resolve().parent.parent / "friday"
MODULES = sorted(FRIDAY.glob("island*.py")) + [
    FRIDAY / "hotkey_spec.py",
    FRIDAY / "backdrop_lag.py",
]
ALWAYS = set(dir(builtins)) | {"__file__", "__name__", "__doc__", "__spec__", "__path__"}


def undefined_names(source: str) -> set[str]:
    tree = ast.parse(source)
    defined: set[str] = set(ALWAYS)
    used: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            (used if isinstance(node.ctx, ast.Load) else defined).add(node.id)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            defined.add(node.name)
        elif isinstance(node, ast.arg):
            defined.add(node.arg)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                defined.add((alias.asname or alias.name).split(".")[0])
        elif isinstance(node, ast.ExceptHandler) and node.name:
            defined.add(node.name)
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            defined.update(node.names)
        elif isinstance(node, ast.MatchAs) and node.name:
            defined.add(node.name)
        elif isinstance(node, ast.MatchStar) and node.name:
            defined.add(node.name)
    return used - defined


def test_the_check_itself_finds_a_leftover_name() -> None:
    assert undefined_names("import os\nx = DEMO_ENV\ny = os.sep\n") == {"DEMO_ENV"}
    assert undefined_names("def f(a):\n    b = a\n    return [c for c in b]\n") == set()


@pytest.mark.parametrize("path", MODULES, ids=lambda p: p.name)
def test_no_undefined_names(path: Path) -> None:
    assert undefined_names(path.read_text(encoding="utf-8")) == set()
