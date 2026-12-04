from types import SimpleNamespace

from friday.lyrics_source import LyricsSource, LyricsStatus

LRC = "[00:01.00]first\n[00:02.50]second"


class NotFoundError(Exception):
    """Same name as the yandex_music exception (matched by name)."""


class FakeTrack:
    def __init__(self, title, artists, lrc=LRC, version=None, error=None):
        self.title = title
        self.version = version
        self.artists = [SimpleNamespace(name=name) for name in artists]
        self._lrc = lrc
        self._error = error
        self.formats: list[str] = []

    def get_lyrics(self, fmt):
        self.formats.append(fmt)
        if self._error:
            raise self._error
        return SimpleNamespace(fetch_lyrics=lambda: self._lrc)


class FakeClient:
    def __init__(self, tracks=None, error=None):
        self._tracks = tracks
        self._error = error
        self.queries: list[str] = []

    def search(self, query, type_):
        self.queries.append(query)
        if self._error:
            raise self._error
        return SimpleNamespace(tracks=SimpleNamespace(results=self._tracks))


def _source(client, token="token"):
    return LyricsSource(token, client_factory=lambda _token: client)


def test_found_returns_parsed_lines() -> None:
    client = FakeClient([FakeTrack("Song", ["Band"])])
    result = _source(client).find("Song", "Band")
    assert result.status is LyricsStatus.FOUND
    assert [(line.start, line.text) for line in result.lines] == [
        (1.0, "first"),
        (2.5, "second"),
    ]


def test_query_is_artist_and_title() -> None:
    client = FakeClient([FakeTrack("Song", ["Band"])])
    _source(client).find("Song", "Band")
    assert client.queries == ["Band Song"]


def test_only_lrc_format_is_requested() -> None:
    track = FakeTrack("Song", ["Band"])
    _source(FakeClient([track])).find("Song", "Band")
    assert track.formats == ["LRC"]


def test_no_token() -> None:
    result = _source(FakeClient([]), token="").find("Song", "Band")
    assert result.status is LyricsStatus.NO_TOKEN


def test_empty_title_means_no_lyrics_without_search() -> None:
    client = FakeClient([FakeTrack("Song", ["Band"])])
    result = _source(client).find("  ", "Band")
    assert result.status is LyricsStatus.NO_LYRICS
    assert client.queries == []


def test_library_not_found_error_means_no_lyrics() -> None:
    track = FakeTrack("Song", ["Band"], error=NotFoundError("no lyrics"))
    result = _source(FakeClient([track])).find("Song", "Band")
    assert result.status is LyricsStatus.NO_LYRICS
    assert result.lines == ()


def test_plain_text_without_stamps_means_no_lyrics() -> None:
    track = FakeTrack("Song", ["Band"], lrc="just words\nno stamps")
    result = _source(FakeClient([track])).find("Song", "Band")
    assert result.status is LyricsStatus.NO_LYRICS


def test_empty_lyrics_text_means_no_lyrics() -> None:
    track = FakeTrack("Song", ["Band"], lrc="")
    assert _source(FakeClient([track])).find("Song", "Band").status is (
        LyricsStatus.NO_LYRICS
    )


def test_no_search_results_means_no_lyrics() -> None:
    for tracks in ([], None):
        result = _source(FakeClient(tracks)).find("Song", "Band")
        assert result.status is LyricsStatus.NO_LYRICS


def test_wrong_title_is_skipped() -> None:
    wrong = FakeTrack("Another song", ["Band"])
    right = FakeTrack("Song", ["Band"], lrc="[00:09.00]right")
    result = _source(FakeClient([wrong, right])).find("Song", "Band")
    assert [line.text for line in result.lines] == ["right"]
    assert wrong.formats == []


def test_only_wrong_matches_means_no_lyrics() -> None:
    client = FakeClient([FakeTrack("Another song", ["Band"])])
    assert _source(client).find("Song", "Band").status is LyricsStatus.NO_LYRICS


def test_other_artist_with_same_title_is_skipped() -> None:
    stranger = FakeTrack("Song", ["Someone else"])
    result = _source(FakeClient([stranger])).find("Song", "Band")
    assert result.status is LyricsStatus.NO_LYRICS
    assert stranger.formats == []


def test_matching_ignores_case_punctuation_and_yo() -> None:
    track = FakeTrack("Ёлка!", ["Группа"])
    result = _source(FakeClient([track])).find("елка", "ГРУППА")
    assert result.status is LyricsStatus.FOUND


def test_one_of_several_artists_is_enough() -> None:
    track = FakeTrack("Song", ["First", "Second"])
    result = _source(FakeClient([track])).find("Song", "Second & Third")
    assert result.status is LyricsStatus.FOUND


def test_unknown_artist_matches_by_title_only() -> None:
    track = FakeTrack("Song", ["Band"])
    assert _source(FakeClient([track])).find("Song", "").status is (LyricsStatus.FOUND)


def test_title_with_version_matches() -> None:
    track = FakeTrack("Song", ["Band"], version="Remastered")
    result = _source(FakeClient([track])).find("Song Remastered", "Band")
    assert result.status is LyricsStatus.FOUND


def test_search_error_is_reported() -> None:
    client = FakeClient(error=RuntimeError("network down"))
    assert _source(client).find("Song", "Band").status is LyricsStatus.ERROR


def test_unexpected_lyrics_error_is_reported() -> None:
    track = FakeTrack("Song", ["Band"], error=RuntimeError("boom"))
    assert _source(FakeClient([track])).find("Song", "Band").status is (
        LyricsStatus.ERROR
    )


def test_client_is_created_once_and_retried_after_factory_error() -> None:
    created: list[int] = []
    client = FakeClient([FakeTrack("Song", ["Band"])])

    def factory(_token):
        created.append(1)
        if len(created) == 1:
            raise RuntimeError("first try fails")
        return client

    source = LyricsSource("token", client_factory=factory)
    assert source.find("Song", "Band").status is LyricsStatus.ERROR
    assert source.find("Song", "Band").status is LyricsStatus.FOUND
    assert source.find("Song", "Band").status is LyricsStatus.FOUND
    assert len(created) == 2


def test_token_and_text_are_never_logged(caplog) -> None:
    track = FakeTrack("Song", ["Band"], lrc="[00:01.00]secret words")
    client = FakeClient([track])
    with caplog.at_level("DEBUG"):
        _source(client, token="SECRET-TOKEN").find("Song", "Band")
    assert "SECRET-TOKEN" not in caplog.text
    assert "secret words" not in caplog.text
