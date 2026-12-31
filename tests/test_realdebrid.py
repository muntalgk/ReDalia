import httpx
import pytest
from conftest import EPISODE, FILM_4K, FILM_HD, MOVIE, SEASON, SERIES

from redalia.debrid.realdebrid import RealDebrid

API = "api.real-debrid.com/rest/1.0"
LINK = "https://real-debrid.test/video"


class Account:
    """The part of Real-Debrid that ReDalia talks to."""

    def __init__(self, network):
        self.network = network
        self.torrents = {}
        self.cached = True
        self.converts = True
        network.on("GET", f"{API}/user", {"type": "premium"})
        network.on("GET", f"{API}/torrents", lambda _r: list(self.torrents.values()))
        network.on("POST", f"{API}/torrents/addMagnet", self.add)
        network.on("POST", f"{API}/unrestrict/link", {"download": LINK})
        self.publish("NEW")

    def publish(self, id_):
        self.network.on("GET", f"{API}/torrents/info/{id_}", lambda _r: self.torrents[id_])
        self.network.on("POST", f"{API}/torrents/selectFiles/{id_}", lambda r: self.select(id_, r))
        self.network.on(
            "DELETE", f"{API}/torrents/delete/{id_}", lambda _r: self.torrents.pop(id_) and None
        )

    def own(self, id_, infohash, status="downloaded", selected=(1, 2, 3)):
        self.torrents[id_] = {
            "id": id_, "hash": infohash, "status": status,
            "files": [{"id": i, "path": f"/F/Fallout.S01E0{i}.mkv", "bytes": i, "selected": int(i in selected)} for i in (1, 2, 3)],
            "links": [f"link-{i}" for i in selected],
        }  # fmt: skip
        self.publish(id_)

    def add(self, request):
        infohash = request.content.decode().split("btih%3A")[1][:40]
        status = "waiting_files_selection" if self.converts else "magnet_conversion"
        self.own("NEW", infohash, status, selected=())
        return {"id": "NEW"}

    def select(self, id_, request):
        chosen = int(request.content.decode().split("files=")[1].split("&")[0])
        self.own(
            id_,
            self.torrents[id_]["hash"],
            "downloaded" if self.cached else "downloading",
            (chosen,),
        )

    def count(self, method, path):
        return len(self.network.calls(method, f"{API}{path}"))


@pytest.fixture
def account(network):
    return Account(network)


def addon(client, **config):
    body = {"config": {"service": "realdebrid", "api_key": "RDKEY", **config}}
    return (
        client.post("/api/config", json=body).json()["manifest_url"].removesuffix("/manifest.json")
    )


def play(client, **config):
    url = f"{addon(client, **config)}/play/series/{SERIES}:1:3/{SEASON}"
    return client.get(url).headers["location"]


def test_the_list_marks_only_what_the_user_owns(client, account):
    account.own("OLD", FILM_HD)
    found = client.get(f"{addon(client)}/stream/movie/{MOVIE}.json").json()["streams"]
    assert [(s["name"], s["url"][-40:]) for s in found] == [
        ("[RD⚡] ReDalia 1080p", FILM_HD),
        ("[RD] ReDalia 2160p", FILM_4K),
    ]


def test_packs_show_their_whole_size_and_come_after_episodes(client, account):
    path = f"/stream/series/{SERIES}:1:3.json"
    found = client.get(addon(client, sort="size") + path).json()["streams"]
    assert [s["url"][-40:] for s in found] == [EPISODE, SEASON]
    assert "100.0 GB (pack)" in found[1]["description"]


def test_play_a_cached_torrent(client, account):
    assert play(client) == LINK
    (unrestrict,) = account.network.calls("POST", f"{API}/unrestrict/link")
    assert unrestrict.content == b"link=link-3"
    assert "NEW" in account.torrents


def test_play_from_the_library_adds_nothing(client, account):
    account.own("OLD", SEASON, selected=(2, 3))
    assert play(client) == LINK
    (unrestrict,) = account.network.calls("POST", f"{API}/unrestrict/link")
    assert unrestrict.content == b"link=link-3"
    assert account.count("POST", "/torrents/addMagnet") == 0


def test_a_library_torrent_without_the_file_is_added_again(client, account):
    account.own("OLD", SEASON, selected=(1,))
    assert play(client) == LINK
    assert set(account.torrents) == {"OLD", "NEW"}


def test_uncached_leaves_no_trace(client, account):
    account.cached = False
    assert play(client).endswith("/not_cached.it.mp4")
    assert account.torrents == {}


def test_uncached_is_kept_on_request_and_never_added_twice(client, account):
    account.cached = False
    assert play(client, uncached=True).endswith("/downloading.it.mp4")
    assert play(client, uncached=True).endswith("/downloading.it.mp4")
    assert "NEW" in account.torrents
    assert account.count("POST", "/torrents/addMagnet") == 1


def test_a_magnet_without_metadata_is_removed(client, account):
    account.converts = False
    assert play(client, uncached=True).endswith("/not_cached.it.mp4")
    assert account.torrents == {}


def test_a_failure_never_deletes_what_was_already_there(client, account):
    account.own("NEW", SEASON, status="magnet_conversion", selected=())
    account.converts = False  # Real-Debrid answers with the id of the existing torrent
    assert play(client).endswith("/not_cached.it.mp4")
    assert "NEW" in account.torrents


def test_refused_release(client, account):
    account.network.on(
        "POST", f"{API}/torrents/addMagnet", {"error": "infringing_file", "error_code": 35}, 451
    )
    assert play(client).endswith("/blocked.it.mp4")


def test_free_accounts_are_refused(client, account):
    account.network.on("GET", f"{API}/user", {"type": "free"})
    body = {"config": {"service": "realdebrid", "api_key": "RDKEY"}}
    response = client.post("/api/config", json=body)
    assert (response.status_code, response.json()["detail"]) == (400, "invalid_key")


@pytest.mark.parametrize("stated", [True, False])
def test_a_large_library_is_read_to_the_end(client, account, monkeypatch, stated):
    monkeypatch.setattr(RealDebrid, "page_size", 2)
    for n in range(4):
        account.own(f"T{n}", str(n) * 40)
    account.own("NEW", SEASON, status="magnet_conversion", selected=())
    account.converts = False  # adding it again answers with the same id

    def page(request):
        first = (int(request.url.params["page"]) - 1) * 2
        headers = {"x-total-count": str(len(account.torrents))} if stated else {}
        found = list(account.torrents.values())[first : first + 2]
        return httpx.Response(200, json=found, headers=headers)

    account.network.on("GET", f"{API}/torrents", page)
    assert play(client).endswith("/not_cached.it.mp4")
    assert "NEW" in account.torrents


def test_nothing_is_deleted_when_the_library_is_not_whole(client, account):
    def page(_request):
        return httpx.Response(200, json=[], headers={"x-total-count": "1"})

    account.network.on("GET", f"{API}/torrents", page)
    account.cached = False
    assert play(client).endswith("/not_cached.it.mp4")
    assert "NEW" in account.torrents
