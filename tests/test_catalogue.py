import asyncio

import httpx
import pytest
from conftest import COMPLETE, EPISODE, FILM_4K, FILM_HD, MOVIE, ROWS, SEASON, SERIES, make_dalia

from redalia.catalogue import Catalogue, CatalogueError

URL = "https://dalia.test/torrents.db"


class Site:
    def __init__(self, content: bytes):
        self.content, self.etag = content, '"v1"'

    def __call__(self, request):
        if request.headers.get("if-none-match") == self.etag:
            return httpx.Response(304)
        return httpx.Response(200, content=self.content, headers={"etag": self.etag})


def catalogue(source, tmp_path, site=None):
    http = httpx.AsyncClient(transport=httpx.MockTransport(site)) if site else None
    return Catalogue(str(source), tmp_path / "data", http)


def hashes(torrents):
    return {t.infohash for t in torrents}


def test_download_only_when_changed(tmp_path):
    async def run():
        site = Site(make_dalia(tmp_path / "a.db").read_bytes())
        dalia = catalogue(URL, tmp_path, site)
        assert await dalia.refresh() is True
        assert dalia.stats == {"torrents": 6, "titles": 2}
        assert await dalia.refresh() is False
        # a restart starts from the saved copy, and still knows its version
        assert await catalogue(URL, tmp_path, site).refresh() is False

        site.content, site.etag = make_dalia(tmp_path / "b.db", ROWS[:1]).read_bytes(), '"v2"'
        assert await dalia.refresh() is True
        assert dalia.stats["torrents"] == 1

    asyncio.run(run())


@pytest.mark.parametrize("content", [b"<html>not a database</html>" * 50, b""])
def test_a_bad_download_never_replaces_a_good_copy(tmp_path, content):
    async def run():
        site = Site(make_dalia(tmp_path / "a.db").read_bytes())
        dalia = catalogue(URL, tmp_path, site)
        await dalia.refresh()
        site.content, site.etag = content, '"v2"'
        with pytest.raises(CatalogueError):
            await dalia.refresh()
        assert hashes(await dalia.movie(MOVIE)) == {FILM_4K, FILM_HD}
        assert not (tmp_path / "data/dalia.tmp").exists()

    asyncio.run(run())


def test_queries(tmp_path):
    async def run():
        dalia = catalogue(make_dalia(tmp_path / "a.db"), tmp_path)
        assert await dalia.movie(MOVIE) == []  # nothing yet, and no failure
        await dalia.refresh()
        assert hashes(await dalia.episode(SERIES, 1, 3)) == {EPISODE, SEASON}
        assert hashes(await dalia.episode(SERIES, 2, 1)) == {COMPLETE}
        assert hashes(await dalia.search("toy story")) == {FILM_4K, FILM_HD}
        assert hashes(await dalia.search("fallout_s01e03")) == {EPISODE}
        assert hashes(await dalia.search('toy" OR "fallout')) == set()
        assert hashes(await dalia.search(imdb_id=MOVIE)) == {FILM_4K, FILM_HD}
        assert await dalia.search() == []

    asyncio.run(run())


def test_a_download_too_large_is_refused(tmp_path, monkeypatch):
    async def run():
        site = Site(make_dalia(tmp_path / "a.db").read_bytes())
        dalia = catalogue(URL, tmp_path, site)
        monkeypatch.setattr("redalia.catalogue.MAX_BYTES", len(site.content) - 1)
        with pytest.raises(CatalogueError):
            await dalia.refresh()
        monkeypatch.setattr("redalia.catalogue.MAX_BYTES", len(site.content))
        assert await dalia.refresh() is True

    asyncio.run(run())
