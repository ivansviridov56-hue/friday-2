"""Desktop entry point (works from pythonw.exe without a preset working directory)."""
from __future__ import annotations

import sys
from pathlib import Path


def ensure_project_on_path(project_root: Path | None = None) -> Path:
    root = (
        project_root.resolve()
        if project_root is not None
        else Path(__file__).resolve().parent.parent
    )
    root_str = str(root)
    if root_str not in sys.path:
        sys.path.insert(0, root_str)
    return root


def main() -> None:
    ensure_project_on_path()
    from friday.voice import main as voice_main

    voice_main()


if __name__ == "__main__":
    main()
