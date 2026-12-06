"""Windows media sessions (SMTC) adapter. Live-checked, no unit tests.

The only module that imports winsdk. Everything else uses the MediaSession
protocol from friday.music.
"""

from __future__ import annotations

from friday.music import NowPlaying, PlaybackStatus
from friday.track_position import TimelineSnapshot

try:
    from winsdk.windows.media.control import (
        GlobalSystemMediaTransportControlsSessionManager as Manager,
    )
except ImportError:
    Manager = None

# Values seen in the live probe: 4 = playing, 5 = paused.
_STATUS = {4: PlaybackStatus.PLAYING, 5: PlaybackStatus.PAUSED}


class SmtcSession:
    def __init__(self, raw) -> None:
        self._raw = raw

    @property
    def app_id(self) -> str:
        return self._raw.source_app_user_model_id or ""

    async def now_playing(self) -> NowPlaying:
        props = await self._raw.try_get_media_properties_async()
        code = int(self._raw.get_playback_info().playback_status)
        return NowPlaying(
            title=props.title or "",
            artist=props.artist or "",
            status=_STATUS.get(code, PlaybackStatus.OTHER),
        )

    def timeline(self) -> TimelineSnapshot:
        """Position, duration and the time of the reading (see track_position)."""
        info = self._raw.get_timeline_properties()
        code = int(self._raw.get_playback_info().playback_status)
        return TimelineSnapshot(
            position=info.position.total_seconds(),
            updated_at=info.last_updated_time.timestamp(),
            duration=info.end_time.total_seconds(),
            playing=_STATUS.get(code) is PlaybackStatus.PLAYING,
        )

    async def thumbnail_bytes(self) -> bytes | None:
        """Cover of the current track as raw image bytes, or None if there is none."""
        from winsdk.windows.storage.streams import (
            Buffer,
            DataReader,
            InputStreamOptions,
        )

        props = await self._raw.try_get_media_properties_async()
        ref = props.thumbnail
        if ref is None:
            return None
        stream = await ref.open_read_async()
        size = int(stream.size)
        if size <= 0:
            return None
        buffer = Buffer(size)
        await stream.read_async(buffer, size, InputStreamOptions.READ_AHEAD)  # type: ignore[attr-defined]
        data = bytearray(buffer.length)
        DataReader.from_buffer(buffer).read_bytes(data)  # type: ignore
        return bytes(data)

    def can_seek(self) -> bool:
        """Does the player say it accepts a new playback position?"""
        controls = self._raw.get_playback_info().controls
        return bool(controls.is_playback_position_enabled)

    async def seek(self, seconds: float) -> bool:
        """Ask the player to jump to `seconds`; True only says the request was sent."""
        ticks = int(max(0.0, seconds) * 10_000_000)  # Windows counts in 100 ns
        return bool(await self._raw.try_change_playback_position_async(ticks))

    async def play(self) -> bool:
        return bool(await self._raw.try_play_async())

    async def pause(self) -> bool:
        return bool(await self._raw.try_pause_async())

    async def skip_next(self) -> bool:
        return bool(await self._raw.try_skip_next_async())

    async def skip_previous(self) -> bool:
        return bool(await self._raw.try_skip_previous_async())


async def list_sessions() -> list[SmtcSession]:
    if Manager is None:
        raise RuntimeError("winsdk is not installed (pip install winsdk)")
    manager = await Manager.request_async()
    raw_sessions = manager.get_sessions()
    if raw_sessions is None:
        return []
    return [SmtcSession(raw) for raw in raw_sessions]
