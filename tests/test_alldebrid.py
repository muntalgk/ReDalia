import asyncio
import logging
from urllib.parse import parse_qs

import httpx
import pytest
from conftest import FILM_4K, FILM_HD, MOVIE, SEASON, SERIES

API = "api.alldebrid.com"
LINK = "https://alldebrid.test/video"
READY, DOWNLOADING, EXPIRED = 4, 1, 11


def ok(data):
    return {"status": "success", "data": data}


def fail(code):
    return {"status": "error", "error": {"code": code, "message": "sent to me@example.com"}}


def sent(request):
    return {key: values[0] for key, values in parse_qs(request.content.decode()).items()}


class Account:
    """The part of AllDebrid that ReDalia talks to."""

    def __init__(self, network):
        self.network = network
        self.magnets = {}
        self.cached = True
        self.episodes = (1, 2, 3)
        network.on("GET", f"{API}/v4/user", ok({"user": {"isPremium": True}}))
        network.on(
            "GET",
            f"{API}/v4.1/magnet/status",
            lambda _r: ok({"magnets": list(self.magnets.values())}),
        )
        network.on("POST", f"{API}/v4/magnet/upload", self.add)
        network.on("POST", f"{API}/v4/magnet/files", self.files)
        network.on("POST", f"{API}/v4/magnet/delete", self.delete)
        network.on("POST", f"{API}/v4/link/unlock", ok({"link": LINK}))

    def own(self, id_, infohash, status=READY):
        self.magnets[id_] = {"id": id_, "hash": infohash, "statusCode": status}

    def add(self, request):
        infohash = sent(request)["magnets[]"].removeprefix("magnet:?xt=urn:btih:")
        id_ = next((i for i, m in self.magnets.items() if m["hash"] == infohash), 99)
        self.own(id_, infohash, READY if self.cached else DOWNLOADING)
        return ok({"magnets": [{"id": id_, "hash": infohash, "ready": self.cached}]})

    def files(self, request):
        inside = [{"n": f"Fallout.S01E0{e}.mkv", "s": e, "l": f"file-{e}"} for e in self.episodes]
        tree = [{"n": "Season 1", "e": inside}, {"n": "poster.jpg", "s": 9, "l": "poster"}]
        return ok({"magnets": [{"id": sent(request)["id[]"], "files": tree}]})

    def delete(self, request):
        del self.magnets[int(sent(request)["id"])]
        return ok({"message": "deleted"})

    def calls(self, path):
        return self.network.calls("POST", f"{API}{path}")


@pytest.fixture
def account(network):
    return Account(network)


def save(client, **config):
    body = {"config": {"service": "alldebrid", "api_key": "ADKEY", **config}}
    return client.post("/api/config", json=body)


def addon(client, **config):
    return save(client, **config).json()["manifest_url"].removesuffix("/manifest.json")


def play(client, **config):
    url = f"{addon(client, **config)}/play/series/{SERIES}:1:3/{SEASON}"
    return client.get(url).headers["location"]


def test_the_list_marks_only_what_the_user_owns(client, account):
    account.own(1, FILM_HD.upper())
    account.own(2, FILM_4K, DOWNLOADING)
    found = client.get(f"{addon(client)}/stream/movie/{MOVIE}.json").json()["streams"]
    assert [(s["name"], s["url"][-40:]) for s in found] == [
        ("[AD⚡] ReDalia 1080p", FILM_HD),
        ("[AD] ReDalia 2160p", FILM_4K),
    ]


def test_play_a_cached_torrent(client, account):
    assert play(client) == LINK
    (unlock,) = account.calls("/v4/link/unlock")
    assert sent(unlock) == {"link": "file-3"}
    assert unlock.headers["authorization"] == "Bearer ADKEY"
    assert set(account.magnets) == {99}


def test_play_from_the_library_adds_nothing(client, account):
    account.own(1, SEASON)
    assert play(client) == LINK
    assert account.calls("/v4/magnet/upload") == []


def test_an_expired_magnet_is_added_again(client, account):
    account.own(1, SEASON, EXPIRED)
    assert play(client) == LINK
    assert len(account.calls("/v4/magnet/upload")) == 1


def test_uncached_leaves_no_trace(client, account):
    account.cached = False
    assert play(client).endswith("/not_cached.it.mp4")
    assert account.magnets == {}


def test_uncached_is_kept_on_request_and_never_added_twice(client, account):
    account.cached = False
    assert play(client, uncached=True).endswith("/downloading.it.mp4")
    assert play(client, uncached=True).endswith("/downloading.it.mp4")
    assert set(account.magnets) == {99}
    assert len(account.calls("/v4/magnet/upload")) == 1


def test_a_torrent_without_the_episode_is_removed(client, account):
    account.episodes = (1, 2)
    assert play(client).endswith("/no_file.it.mp4")
    assert account.magnets == {}


def test_a_missing_file_is_logged_without_saying_who_asked(client, account, caplog):
    caplog.set_level(logging.DEBUG, logger="redalia")
    account.episodes = (1, 2)
    link = addon(client)
    client.get(f"{link}/play/series/{SERIES}:1:3/{SEASON}")
    assert f"alldebrid: no_file: none fits in {SEASON} for S01E03" in caplog.text
    for private in (link.rsplit("/", 1)[1], "ADKEY", "testclient", SERIES):
        assert private not in caplog.text


def test_a_failure_never_deletes_what_was_already_there(client, account):
    account.own(1, SEASON, EXPIRED)  # added again, AllDebrid answers with the same id
    account.cached = False
    assert play(client).endswith("/not_cached.it.mp4")
    assert set(account.magnets) == {1}


@pytest.mark.parametrize(
    ("answers", "ends"),
    [
        ([{"status": 1}, {"status": 2, "link": LINK}], LINK),
        ([{"status": 3}], "/error.it.mp4"),
        ([{"status": 1}] * 3, "/downloading.it.mp4"),
    ],
)
def test_a_link_that_takes_time(client, account, answers, ends):
    account.network.on("POST", f"{API}/v4/link/unlock", ok({"link": "", "delayed": 7}))
    left = iter(answers)
    account.network.on("POST", f"{API}/v4/link/delayed", lambda _r: ok(next(left)))
    assert play(client).endswith(ends)
    assert len(account.calls("/v4/link/delayed")) == len(answers)
    # only a link that may still come is worth keeping the magnet
    assert bool(account.magnets) == (ends != "/error.it.mp4")


def test_a_slow_link_goes_on_from_where_it_was(client, account):
    account.network.on("POST", f"{API}/v4/link/unlock", ok({"link": "", "delayed": 7}))
    account.network.on("POST", f"{API}/v4/link/delayed", ok({"status": 1}))
    assert play(client).endswith("/downloading.it.mp4")
    account.network.on("POST", f"{API}/v4/link/unlock", ok({"link": LINK}))
    assert play(client) == LINK
    assert len(account.calls("/v4/magnet/upload")) == 1


def test_two_plays_at_once_do_not_remove_each_other(client, account):
    account.episodes = (3,)
    base = addon(client)

    async def slowly(request):
        await asyncio.sleep(0.005)
        return account.network(request)

    async def run():
        # the same application, with a network slow enough for the two to overlap
        app = client.app
        app.state.http._transport = httpx.MockTransport(slowly)
        transport = httpx.ASGITransport(app)
        async with httpx.AsyncClient(transport=transport, base_url="https://redalia.test") as http:
            urls = [f"{base}/play/series/{SERIES}:1:{e}/{SEASON}" for e in (3, 2)]
            return [r.headers["location"] for r in await asyncio.gather(*map(http.get, urls))]

    good, missing = asyncio.run(run())
    assert good == LINK
    assert missing.endswith("/no_file.it.mp4")
    assert set(account.magnets) == {99}


@pytest.mark.parametrize(
    ("code", "video"),
    [
        ("MAGNET_TOO_MANY_ACTIVE", "limit"),
        ("MAGNET_TOO_MANY", "limit"),
        ("MAGNET_NO_SERVER", "blocked"),
        ("MAGNET_MUST_BE_PREMIUM", "invalid_key"),
        ("AUTH_BLOCKED", "new_device"),
        ("SOMETHING_NEW", "error"),
    ],
)
@pytest.mark.parametrize("inside", [False, True])
def test_refusals_explain_themselves(client, account, code, video, inside):
    # an error comes for the whole request, or for the magnet inside a good answer
    answer = ok({"magnets": [{"error": {"code": code}}]}) if inside else fail(code)
    account.network.on("POST", f"{API}/v4/magnet/upload", answer)
    location = play(client)
    assert location.endswith(f"/{video}.it.mp4")
    assert client.get(location).status_code == 200


def test_too_many_requests(client, account):
    account.network.on("POST", f"{API}/v4/magnet/upload", None, 429)
    assert play(client).endswith("/limit.it.mp4")


@pytest.mark.parametrize(
    ("answer", "problem"),
    [
        (ok({"user": {"isPremium": False}}), "invalid_key"),
        (fail("AUTH_BAD_APIKEY"), "invalid_key"),
        (fail("AUTH_BLOCKED"), "new_device"),
    ],
)
def test_keys_that_cannot_be_used(client, account, answer, problem):
    account.network.on("GET", f"{API}/v4/user", answer)
    response = save(client)
    assert (response.status_code, response.json()["detail"]) == (400, problem)


def test_a_new_place_to_confirm_shows_in_the_list(client, account):
    base = addon(client)
    account.network.on("GET", f"{API}/v4.1/magnet/status", fail("AUTH_BLOCKED"))
    (only,) = client.get(f"{base}/stream/movie/{MOVIE}.json").json()["streams"]
    assert "email" in only["description"]
    assert "example.com" not in only["description"]


def test_an_answer_in_another_shape_is_a_failure_of_the_service(client, account):
    account.magnets[1] = {"id": 1, "hash": SEASON}  # no status
    assert play(client).endswith("/error.it.mp4")
