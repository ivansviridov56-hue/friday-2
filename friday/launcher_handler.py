"""Command-chain handler for launching apps, websites and scenes."""

from __future__ import annotations

import logging
from collections.abc import Callable

from friday.assistant import CommandReply
from friday.launcher_actions import LauncherActions
from friday.launcher_catalog import LauncherCatalog
from friday.launcher_commands import LauncherCommandKind, parse_launcher_command

log = logging.getLogger(__name__)

Handler = Callable[[str], CommandReply | None]


def make_launcher_handler(
    actions: LauncherActions,
    catalog: LauncherCatalog,
) -> Handler:
    """Return a command-chain handler for local app, site and scene launch commands."""

    def handle(text: str) -> CommandReply | None:
        request = parse_launcher_command(text, catalog)
        if request is None:
            return None
        try:
            if request.kind is LauncherCommandKind.RUN_SCENE:
                reply = actions.run_scene(request.key)
            else:
                reply = actions.open_target(request.key)
        except Exception:
            log.exception("launcher action failed for %s (%s)", request.kind, request.key)
            return CommandReply("Не получилось выполнить запуск.", spoken=True)
        return CommandReply(reply, spoken=True)

    return handle
