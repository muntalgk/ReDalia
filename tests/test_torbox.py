import json

import pytest
from conftest import EPISODE, FILM_4K, FILM_HD, MOVIE, OTHER_EPISODE, SEASON, SERIES

API = "api.torbox.app/v1/api"
KEY = "torbox-key"


def ok(data):
    return {"success": True, "error": None, "detail": "", "data": data}


def fail(code):
    return {"success": False, "error": code, "detail": "", "data": None}


def files(*names):
    return [{"id": i, "name": n, "size": (i + 1) * 2**30} for i, n in enumerate(names)]


@pytest.fixture
def torbox(network):
    network.on("GET", f"{API}/user/me", ok({"plan": 2}))
    network.on(
        "POST",
        f"{API}/torrents/checkcached",
        ok({
            FILM_HD: {"hash": FILM_HD, "files": files("Toy.Story.1080p.mkv")},
            EPISODE: {"hash": EPISODE, "files": files("Fallout.S01E03.1080p.mkv")},
            SEASON: {"hash": SEASON, "files": files(*(f"F/Fallout.S01E0{i}.2160p.mkv" for i in (1, 2, 3)))},
        }),
    )  # fmt: skip
    return network


def addon(client, **config):
    body = {"config": {"service": "torbox", "api_key": KEY, **config}}
    response = client.post("/api/config", json=body)
    assert response.status_code == 200, response.text
    return response.json()["manifest_url"].removesuffix("/manifest.json")


def streams(client, base, path):
    return client.get(f"{base}/stream/{path}.json").json()["streams"]


def test_a_series_episode(client, torbox):
    base = addon(client)
    pack, single = streams(client, base, f"series/{SERIES}:1:3")
    assert pack["name"] == "[TB⚡] ReDalia 2160p"
    assert "📁 Fallout · S01E03" in pack["description"]
    assert "📦 3.0 GB" in pack["description"]  # the file, not the pack
    assert pack["url"] == f"{base}/play/series/{SERIES}:1:3/{SEASON}"
    assert pack["behaviorHints"]["filename"] == "Fallout.S01E03.2160p.mkv"
    assert single["url"].endswith(EPISODE)
    assert not any("title" in s or "infoHash" in s for s in (pack, single))


def test_a_pack_without_the_episode_is_left_out(client, torbox):
    found = streams(client, addon(client), f"series/{SERIES}:1:5")
    assert found == []  # OTHER_EPISODE is not cached, SEASON lacks episode 5
    sent = json.loads(torbox.calls("POST", f"{API}/torrents/checkcached")[0].content)
    assert set(sent["hashes"]) == {OTHER_EPISODE, SEASON}


def test_a_pack_numbered_across_seasons(client, torbox):
    """Cinemeta tells how long the season is, both for the list and for the link."""
    videos = [{"season": 1, "episode": e} for e in (1, 2, 3)]
    url = f"v3-cinemeta.strem.io/meta/series/{SERIES}.json"
    torbox.on("GET", url, {"meta": {"name": "Fallout", "videos": videos}})
    names = files("F/041 - A.mkv", "F/042 - B.mkv", "F/043 - C.mkv")
    pack = {"hash": SEASON, "files": names}
    torbox.on("POST", f"{API}/torrents/checkcached", ok({SEASON: pack}))
    details = {"download_present": True, "files": names}
    torbox.on("POST", f"{API}/torrents/createtorrent", ok({"torrent_id": 9, "details": details}))
    torbox.on("GET", f"{API}/torrents/requestdl", ok("https://cdn.test/video"))
    (found,) = streams(client, addon(client), f"series/{SERIES}:1:2")
    assert found["behaviorHints"]["filename"] == "042 - B.mkv"
    assert client.get(found["url"]).headers["location"] == "https://cdn.test/video"
    (link,) = torbox.calls("GET", f"{API}/torrents/requestdl")
    assert link.url.params["file_id"] == "1"


def test_uncached_releases_are_listed_only_on_request(client, torbox):
    path = f"movie/{MOVIE}"
    assert [s["name"] for s in streams(client, addon(client), path)] == ["[TB⚡] ReDalia 1080p"]
    names = [s["name"] for s in streams(client, addon(client, uncached=True), path)]
    assert names == ["[TB⚡] ReDalia 1080p", "[TB⏳] ReDalia 2160p"]


def test_filters(client, torbox):
    path = f"movie/{MOVIE}"
    everything = {"uncached": True}
    assert len(streams(client, addon(client, **everything, max_results=1), path)) == 1
    only_4k = streams(client, addon(client, **everything, resolutions=["2160p"]), path)
    assert [s["url"][-40:] for s in only_4k] == [FILM_4K]
    small = streams(client, addon(client, **everything, max_size_gb=10), path)
    assert [s["url"][-40:] for s in small] == [FILM_HD]


def test_custom_text(client, torbox):
    base = addon(
        client,
        preset="custom",
        name_template="{service_name}",
        description_template="{title}[[ ({year})]]",
    )
    (stream,) = streams(client, base, f"movie/{MOVIE}")
    assert (stream["name"], stream["description"]) == ("TorBox", "Toy Story (1995)")


def test_works_without_cinemeta(client, torbox):
    torbox.routes.pop(("GET", f"v3-cinemeta.strem.io/meta/movie/{MOVIE}.json"))
    (stream,) = streams(client, addon(client), f"movie/{MOVIE}")
    assert "📁 Toy Story\n" in stream["description"]


def test_play(client, torbox):
    torbox.on(
        "POST",
        f"{API}/torrents/createtorrent",
        ok({"torrent_id": 9, "details": {
            "download_present": True,
            "files": files(*(f"Fallout.S01E0{i}.mkv" for i in (1, 2, 3))),
        }}),
    )  # fmt: skip
    torbox.on("GET", f"{API}/torrents/requestdl", ok("https://cdn.test/video"))
    url = f"{addon(client)}/play/series/{SERIES}:1:3/{SEASON}"
    for method in ("GET", "HEAD", "GET"):
        response = client.request(method, url)
        assert (response.status_code, response.headers["location"]) == (
            302,
            "https://cdn.test/video",
        )
    (create,) = torbox.calls("POST", f"{API}/torrents/createtorrent")  # once for all of them
    assert create.headers["content-type"].startswith("multipart/form-data")
    assert b'name="add_only_if_cached"\r\n\r\ntrue' in create.content
    (link,) = torbox.calls("GET", f"{API}/torrents/requestdl")
    assert dict(link.url.params) == {"token": KEY, "torrent_id": "9", "file_id": "2"}


def test_plain_numbers_mean_the_same_file_in_the_list_and_on_play(client, torbox):
    pack = files("Ep 01 - A.mkv", "Ep 02 - B.mkv", "Ep 03 - C.mkv")
    torbox.on("POST", f"{API}/torrents/checkcached", ok({SEASON: {"files": pack}}))
    details = {"download_present": True, "files": pack}
    torbox.on("POST", f"{API}/torrents/createtorrent", ok({"torrent_id": 9, "details": details}))
    torbox.on("GET", f"{API}/torrents/requestdl", ok("https://cdn.test/video"))
    (stream,) = streams(client, addon(client), f"series/{SERIES}:1:3")
    assert stream["behaviorHints"]["filename"] == "Ep 03 - C.mkv"
    client.get(stream["url"])
    (link,) = torbox.calls("GET", f"{API}/torrents/requestdl")
    assert link.url.params["file_id"] == "2"


@pytest.mark.parametrize(
    ("answer", "status", "video"),
    [
        (fail("DOWNLOAD_NOT_CACHED"), 404, "not_cached"),
        (fail("ACTIVE_LIMIT"), 429, "limit"),
        (fail("BAD_TOKEN"), 401, "invalid_key"),
        (fail("AUTH_ERROR"), 403, "invalid_key"),
        (fail("ITEM_NOT_ALLOWED"), 403, "blocked"),
        (ok({"torrent_id": 9, "details": {"download_present": False, "files": []}}), 200, "downloading"),
        ("<html>", 502, "error"),
    ],
)  # fmt: skip
def test_failed_play_explains_itself(client, torbox, answer, status, video):
    torbox.on("POST", f"{API}/torrents/createtorrent", answer, status)
    url = f"{addon(client, language='en')}/play/movie/{MOVIE}/{FILM_HD}"
    location = client.get(url).headers["location"]
    assert location == f"https://redalia.test/static/videos/{video}.en.mp4"
    assert client.get(location).headers["content-type"] == "video/mp4"


def test_a_failure_is_not_remembered(client, torbox):
    url = f"{addon(client)}/play/movie/{MOVIE}/{FILM_HD}"
    torbox.on("POST", f"{API}/torrents/createtorrent", fail("ACTIVE_LIMIT"), 429)
    client.get(url)
    details = {"download_present": True, "files": files("film.mkv")}
    torbox.on("POST", f"{API}/torrents/createtorrent", ok({"torrent_id": 9, "details": details}))
    torbox.on("GET", f"{API}/torrents/requestdl", ok("https://cdn.test/video"))
    assert client.get(url).headers["location"] == "https://cdn.test/video"


def test_expired_subscription_shows_in_the_list(client, torbox):
    base = addon(client)
    torbox.on("POST", f"{API}/torrents/checkcached", fail("BAD_TOKEN"), 401)
    (stream,) = streams(client, base, f"movie/{MOVIE}")
    assert stream["externalUrl"] == f"{base}/configure"
    assert "chiave" in stream["description"]
