"""Glue: WindowsCommandRequest -> WindowsActions -> CommandReply.

make_windows_handler() returns a plain Handler the command chain can use.
Successful volume actions keep TTS quiet and skip island text so the island
shows the volume slider cleanly instead of printing words.
"""

from __future__ import annotations

import logging
from collections.abc import Callable

from friday.assistant import CommandReply
from friday.windows_actions import WindowsActions
from friday.windows_commands import WindowsCommand, parse_windows_command

log = logging.getLogger(__name__)

Handler = Callable[[str], CommandReply | None]

_VOLUME_COMMANDS = frozenset(
    {
        WindowsCommand.VOLUME_UP,
        WindowsCommand.VOLUME_DOWN,
        WindowsCommand.VOLUME_SET,
        WindowsCommand.VOLUME_MUTE,
        WindowsCommand.VOLUME_UNMUTE,
    }
)


def make_windows_handler(actions: WindowsActions) -> Handler:
    """Return a command-chain handler for Windows control phrases."""

    def handle(text: str) -> CommandReply | None:
        request = parse_windows_command(text)
        if request is None:
            return None

        cmd = request.command
        try:
            if cmd is WindowsCommand.VOLUME_UP:
                reply = (
                    actions.volume_up()
                    if request.percent is None
                    else actions.volume_up(request.percent)
                )
            elif cmd is WindowsCommand.VOLUME_DOWN:
                reply = (
                    actions.volume_down()
                    if request.percent is None
                    else actions.volume_down(request.percent)
                )
            elif cmd is WindowsCommand.VOLUME_SET:
                reply = actions.volume_set(request.percent or 0)
            elif cmd is WindowsCommand.VOLUME_MUTE:
                reply = actions.volume_mute()
            elif cmd is WindowsCommand.VOLUME_UNMUTE:
                reply = actions.volume_unmute()
            elif cmd is WindowsCommand.MINIMIZE_ALL:
                reply = actions.minimize_all()
            elif cmd is WindowsCommand.LOCK:
                reply = actions.lock_pc()
            elif cmd is WindowsCommand.OPEN_SETTINGS:
                reply = actions.open_settings()
            else:
                log.warning("unhandled windows command: %s", cmd)
                return None
        except Exception:
            log.exception("windows action failed for %s", cmd)
            return CommandReply("Что-то пошло не так.", spoken=True)

        if cmd in _VOLUME_COMMANDS and not reply.startswith(("Не ", "Это ")):
            return CommandReply(reply, spoken=False, island=False)
        return CommandReply(reply, spoken=True)

    return handle
