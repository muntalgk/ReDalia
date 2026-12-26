"""The Torznab feed, read the way its clients do."""

import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime

import pytest
from conftest import COMPLETE, EPISODE, FILM_4K, FILM_HD, MOVIE, OTHER_EPISODE, SEASON, SERIES

from redalia.catalogue import Torrent
from redalia.torznab import MOVIES, results

ATTR = "{http://torznab.com/schemas/2015/feed}attr"
FILMS, EPISODES = {FILM_4K, FILM_HD}, {EPISODE, OTHER_EPISODE, SEASON, COMPLETE}


@pytest.fixture
def ask(make_client):
    client = make_client(torznab_api_enabled=True)

    def get(**params):
        response = client.get("/torznab/api", params=params)
        assert response.status_code == 200
        assert "xml" in response.headers["content-type"]
        return ET.fromstring(response.content)

    return get


def attributes(item):
    return {a.get("name"): a.get("value") for a in item.iter(ATTR)}


def hashes(feed):
    return {attributes(item)["infohash"] for item in feed.iter("item")}


def test_off_unless_asked_for(client):
    assert client.get("/torznab/api", params={"t": "caps"}).status_code == 404


def test_capabilities(ask):
    caps = ask(t="caps")
    assert caps.find("server").get("title") == "ReDalia"
    searching = {s.tag: s.get("supportedParams") for s in caps.find("searching")}
    assert searching == {
        "search": "q",
        "tv-search": "q,season,ep,imdbid",
        "movie-search": "q,imdbid",
    }
    assert [c.get("id") for c in caps.find("categories")] == ["2000", "5000"]


@pytest.mark.parametrize("imdb_id", [MOVIE, MOVIE.removeprefix("tt")])
def test_movie_by_id(ask, imdb_id):
    assert hashes(ask(t="movie", imdbid=imdb_id)) == FILMS


@pytest.mark.parametrize("name", [{"imdbid": SERIES}, {"q": "fallout"}])
def test_episode(ask, name):
    assert hashes(ask(t="tvsearch", season=1, ep=3, **name)) == {EPISODE, SEASON}
    assert hashes(ask(t="tvsearch", season=1, **name)) == {EPISODE, OTHER_EPISODE, SEASON}
    assert hashes(ask(t="tvsearch", season=2, **name)) == {COMPLETE}


def test_parameter_names_ignore_case(ask):
    assert hashes(ask(T="tvsearch", ImdbId=SERIES, Season="01", Ep="03")) == {EPISODE, SEASON}


def test_item(ask):
    feed = ask(t="tvsearch", imdbid=SERIES, season=1, ep=3)
    item = next(i for i in feed.iter("item") if attributes(i)["infohash"] == EPISODE)
    assert item.findtext("title") == "Fallout.S01E03.1080p.WEB-DL.ITA.ENG.H264-GRP"
    assert item.findtext("size") == str(3 * 2**30)
    assert parsedate_to_datetime(item.findtext("pubDate")) <= datetime.now(UTC)
    magnet = item.find("enclosure").get("url")
    assert magnet.startswith(f"magnet:?xt=urn:btih:{EPISODE}&dn=Fallout")
    found = attributes(item)
    assert "seeders" not in found
    assert (found["category"], found["imdbid"], found["magneturl"]) == ("5000", SERIES, magnet)
    assert found["language"] == "Italian, English"


@pytest.mark.parametrize(
    ("params", "expected"),
    [
        # What Prowlarr, Sonarr and Radarr send to test an indexer: it must not be empty.
        ({"t": "search"}, FILMS | EPISODES),
        ({"t": "tvsearch", "cat": "5030,5040"}, EPISODES),
        ({"t": "movie", "cat": "2000"}, FILMS),
        ({"t": "search", "cat": "2000,5000"}, FILMS | EPISODES),
        ({"t": "search", "cat": "2040", "q": "ita"}, {FILM_4K}),
        ({"t": "search", "cat": "5000", "q": "toy story"}, set()),
        ({"t": "search", "cat": "3000"}, set()),
        # Things Dalia does not know must not turn into its latest entries.
        ({"t": "tvsearch", "tvdbid": "416744"}, set()),
        ({"t": "tvsearch", "season": "1"}, set()),
        ({"t": "tvsearch", "q": "fallout", "season": "2024", "ep": "05/31"}, set()),
    ],
)
def test_what_is_found(ask, params, expected):
    assert hashes(ask(**params)) == expected


def test_categories_of_a_free_search(ask):
    found = {
        attributes(i)["infohash"]: i.findtext("category") for i in ask(t="search").iter("item")
    }
    assert found == dict.fromkeys(FILMS, "2000") | dict.fromkeys(EPISODES, "5000")


def test_pages(ask):
    pages = [ask(t="search", limit=4, offset=offset) for offset in (0, 4, 8)]
    assert [len(hashes(page)) for page in pages] == [4, 2, 0]
    assert hashes(pages[0]) | hashes(pages[1]) == FILMS | EPISODES
    response = pages[1].find("channel/{http://torznab.com/schemas/2015/feed}response")
    assert (response.get("offset"), response.get("total")) == ("4", "6")


@pytest.mark.parametrize(
    ("params", "code"),
    [
        ({}, "200"),
        ({"t": "music"}, "202"),
        ({"t": "movie", "imdbid": "toy"}, "201"),
        ({"t": "search", "limit": "-1"}, "201"),
    ],
)
def test_errors(ask, params, code):
    error = ask(**params)
    assert (error.tag, error.get("code")) == ("error", code)


def test_names_that_break_xml():
    torrent = Torrent("a" * 40, MOVIE, 'Tom & Jerry <"È\x0b\ud800"> ITA', 1)
    feed = ET.fromstring(results("x", "http://x", [(torrent, MOVIES)], datetime.now(UTC), 0, 1))
    assert feed.findtext("channel/item/title") == 'Tom & Jerry <"È"> ITA'
