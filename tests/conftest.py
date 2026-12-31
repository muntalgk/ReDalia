"""A small Dalia and a fake network, so that no test leaves the machine."""

import json
import sqlite3
import time

import httpx
import pytest
from fastapi.testclient import TestClient

from redalia import seeders
from redalia.app import create_app
from redalia.debrid.alldebrid import AllDebrid
from redalia.debrid.realdebrid import RealDebrid
from redalia.settings import Settings

MOVIE, SERIES = "tt0114709", "tt12637874"
FILM_4K, FILM_HD, EPISODE, OTHER_EPISODE, SEASON, COMPLETE = (c * 40 for c in "abcdef")

ROWS = [
    (FILM_4K, MOVIE, "Toy Story (1995) 2160p BluRay HDR ITA ENG x265-GRP", 20 * 2**30, None, None, None),
    (FILM_HD, MOVIE, "Toy.Story.1995.iTALiAN.1080p.x264.mkv", 8 * 2**30, None, None, None),
    (EPISODE, SERIES, "Fallout.S01E03.1080p.WEB-DL.ITA.ENG.H264-GRP", 3 * 2**30, 1, 3, None),
    (OTHER_EPISODE, SERIES, "Fallout S01e04-06 1080p ITA", 9 * 2**30, 1, 4, 6),
    (SEASON, SERIES, "Fallout.S01.2160p.WEB-DL.DV.ITA.ENG.H265-MeM", 100 * 2**30, 1, None, None),
    (COMPLETE, SERIES, "Fallout S02-S03 1080p ITA", 90 * 2**30, None, None, None),
]  # fmt: skip


def make_dalia(path, rows=ROWS):
    con = sqlite3.connect(path)
    con.execute(
        """CREATE TABLE torrents (infohash TEXT PRIMARY KEY, imdb_id TEXT NOT NULL,
        name TEXT NOT NULL, size_bytes INTEGER NOT NULL, season INTEGER, episode INTEGER,
        episode_end INTEGER)"""
    )
    con.executemany("INSERT INTO torrents VALUES (?,?,?,?,?,?,?)", rows)
    con.commit()
    con.close()
    return path


class Network:
    """Answers by ``(method, host + path)``; keeps every request for the asserts."""

    def __init__(self):
        self.routes = {}
        self.requests: list[httpx.Request] = []

    def on(self, method, url, answer, status=200):
        self.routes[method, url] = (answer, status)

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        key = (request.method, request.url.host + request.url.path)
        answer, status = self.routes.get(key, ({"error": "not mocked"}, 404))
        if callable(answer):
            answer = answer(request)
        if isinstance(answer, httpx.Response):
            return answer
        return httpx.Response(status, content=b"" if answer is None else json.dumps(answer))

    def calls(self, method, url):
        return [r for r in self.requests if (r.method, r.url.host + r.url.path) == (method, url)]


@pytest.fixture
def network():
    net = Network()
    for type_, id_, name, year in (
        ("movie", MOVIE, "Toy Story", "1995"),
        ("series", SERIES, "Fallout", "2024–"),
    ):
        net.on(
            "GET",
            f"v3-cinemeta.strem.io/meta/{type_}/{id_}.json",
            {"meta": {"name": name, "year": year}},
        )
    return net


@pytest.fixture
def sharing(monkeypatch):
    """What the trackers answer; ``asked`` has the releases of each question."""

    class Sharing(dict):
        pass

    counts = Sharing()
    counts.asked = []

    async def count(_trackers, infohashes):
        counts.asked.append(tuple(infohashes))
        return dict(counts)

    monkeypatch.setattr(seeders, "count", count)
    return counts


@pytest.fixture
def make_client(tmp_path, network, sharing, monkeypatch):
    monkeypatch.setattr(RealDebrid, "poll_seconds", 0)
    monkeypatch.setattr(AllDebrid, "poll_seconds", 0)
    clients = []

    def make(**overrides):
        settings = Settings(
            _env_file=None,
            data_dir=tmp_path / "data",
            dalia_url=str(make_dalia(tmp_path / f"dalia{len(clients)}.db")),
            secret_key="k" * 32,
            **overrides,
        )
        client = TestClient(
            create_app(settings, httpx.MockTransport(network)),
            base_url="https://redalia.test",
            follow_redirects=False,
        )
        client.__enter__()
        clients.append(client)
        deadline = time.monotonic() + 5
        while not client.app.state.catalogue.ready and time.monotonic() < deadline:
            time.sleep(0.01)
        return client

    yield make
    for client in clients:
        client.__exit__(None, None, None)


@pytest.fixture
def client(make_client):
    return make_client()
