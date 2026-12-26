#!/usr/bin/env python3
"""Try ReDalia against the real TorBox, the way Stremio would.

    uv run scripts/check_live.py path/to/file-with-the-api-key

Lists a few titles, opens some of them and reads the first bytes of each video. The torrents
this adds to the account are removed at the end; what was there before is not touched.
"""

import logging
import os
import sys
import time
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from redalia.app import create_app
from redalia.debrid.torbox import TorBox
from redalia.settings import Settings

TITLES = (  # type, id, what it proves, whether to open it
    ("movie", "tt0114709", "movie", True),
    ("series", "tt12637874:1:3", "episode, often inside a season pack", True),
    ("series", "tt1475582:1:2", "episode of an older series", True),
    ("series", "kitsu:45469:7", "Kitsu id", True),
    ("series", "tt0436992:0:2", "special", False),
    ("movie", "tt9999999999", "unknown title", False),
)
VIDEO_STARTS = (b"\x1aE\xdf\xa3", b"RIFF")  # Matroska, AVI


def library(http: httpx.Client) -> set[int]:
    response = http.get(f"{TorBox.api}/torrents/mylist", params={"bypass_cache": "true"})
    response.raise_for_status()
    return {t["id"] for t in response.json()["data"] or []}


class Recorder(httpx.AsyncHTTPTransport):
    """The real network, taking note of the torrents added: the account's list lags behind."""

    def __init__(self) -> None:
        super().__init__()
        self.added: set[int] = set()

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        response = await super().handle_async_request(request)
        if request.url.path.endswith("/createtorrent"):
            await response.aread()
            if response.is_success and (data := response.json().get("data")):
                self.added.add(data["torrent_id"])
        return response


def check(client: TestClient, key: str) -> bool:
    good = True

    def report(ok: bool, text: str) -> None:
        nonlocal good
        good &= ok
        print("  ok  " if ok else " FAIL ", text)

    body = {"config": {"service": "torbox", "api_key": key, "max_results": 50}}
    saved = client.post("/api/config", json=body)
    report(saved.status_code == 200, f"key accepted ({saved.status_code})")
    if saved.status_code != 200:
        return False
    base = saved.json()["manifest_url"].removesuffix("/manifest.json")

    for type_, id_, what, to_open in TITLES:
        started = time.monotonic()
        streams = client.get(f"{base}/stream/{type_}/{id_}.json").json()["streams"]
        elapsed = time.monotonic() - started
        failed = [s for s in streams if "url" not in s]
        report(not failed, f"{what}: {len(streams)} results in {elapsed:.1f}s")
        for stream in failed:
            print("      ", stream["description"])
        if failed or not streams:
            continue
        print("      ", streams[0]["description"].replace("\n", "\n       "))
        if not to_open:
            continue
        stream = streams[0]
        started = time.monotonic()
        link = client.get(stream["url"]).headers["location"]
        elapsed = time.monotonic() - started
        if "/static/videos/" in link:
            report(False, f"play: {link.rsplit('/', 1)[-1]}")
            continue
        with httpx.stream(
            "GET", link, headers={"Range": "bytes=0-1023"}, follow_redirects=True, timeout=30
        ) as video:
            start = next(video.iter_bytes(), b"")
        size = int(video.headers.get("content-range", "/0").rsplit("/", 1)[-1])
        is_video = start.startswith(VIDEO_STARTS) or start[4:8] == b"ftyp"
        report(is_video, f"play: {video.status_code}, a video, link in {elapsed:.1f}s")
        expected = stream["behaviorHints"].get("videoSize")
        report(size == expected, f"it is the file listed: {size} of {expected} bytes")
    return good


def main() -> int:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    key = Path(sys.argv[1]).read_text().strip()
    logging.basicConfig(level=logging.WARNING)
    settings = Settings(data_dir=Path(os.environ.get("DATA_DIR", "data")), access_password="")
    network = Recorder()
    with httpx.Client(headers={"Authorization": f"Bearer {key}"}, timeout=30) as http:
        before = library(http)
        try:
            with TestClient(
                create_app(settings, network), base_url="http://localhost", follow_redirects=False
            ) as client:
                while not client.app.state.catalogue.ready:
                    time.sleep(0.2)
                good = check(client, key)
        finally:
            for id_ in network.added - before:
                answer = http.post(
                    f"{TorBox.api}/torrents/controltorrent",
                    json={"torrent_id": id_, "operation": "delete"},
                )
                print("removed from the account:", id_, answer.status_code)
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
