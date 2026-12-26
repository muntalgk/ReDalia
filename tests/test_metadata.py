import asyncio

import httpx
import pytest

from redalia.metadata import Media, Metadata, parse_id


@pytest.mark.parametrize(
    ("type_", "raw_id", "expected"),
    [
        ("movie", "tt0111161", Media("movie", "tt0111161")),
        ("series", "tt12637874:1:6", Media("series", "tt12637874", 1, 6)),
        ("series", "tt12637874", None),
        ("movie", "tt0111161:1:1", None),
        ("channel", "tt0111161", None),
        ("movie", "tt1 OR 1=1", None),
        ("movie", "", None),
    ],
)
def test_parse_id(type_, raw_id, expected):
    assert parse_id(type_, raw_id) == expected


def test_specials_follow_imdb():
    christmas = parse_id("series", "tt0436992:0:2")
    assert christmas == Media("series", "tt0436992", 2, 0, special=True)
    own_id = parse_id("series", "tt0436992:0:83")
    assert own_id == Media("movie", "tt2779318", special=True)


def test_kitsu(network):
    network.on(
        "GET",
        "anime-kitsu.strem.fun/meta/series/kitsu:45469.json",
        {"meta": {"videos": [
            {"id": "kitsu:45469:7", "imdb_id": "tt11126994", "imdbSeason": 1, "imdbEpisode": 7},
            {"id": "kitsu:45469:8"},
        ]}},
    )  # fmt: skip

    async def run():
        metadata = Metadata(httpx.AsyncClient(transport=httpx.MockTransport(network)))
        found = await metadata.resolve_id("series", "kitsu:45469:7")
        assert found == Media("series", "tt11126994", 1, 7)
        assert await metadata.resolve_id("series", "kitsu:45469:8") is None
        assert await metadata.resolve_id("series", "kitsu:99:1") is None  # upstream says 404

    asyncio.run(run())
