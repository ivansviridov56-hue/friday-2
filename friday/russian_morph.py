"""One lazily loaded Russian dictionary for speech and weather."""
from __future__ import annotations

import threading
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import pymorphy3

_lock = threading.Lock()
_analyzer: pymorphy3.MorphAnalyzer | None = None


def russian_analyzer() -> pymorphy3.MorphAnalyzer:
    """Serialize first use so concurrent requests cannot load two dictionaries."""
    global _analyzer
    with _lock:
        if _analyzer is None:
            import pymorphy3

            _analyzer = pymorphy3.MorphAnalyzer(lang="ru")
        return _analyzer
