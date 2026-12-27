import pytest
from conftest import COMPLETE, EPISODE, FILM_4K, FILM_HD, MOVIE, SEASON, SERIES
from test_app import save, token

from redalia.catalogue import Torrent
from redalia.config import UserConfig
from redalia.p2p import is_playable


def streams(client, id_, type_="movie", **config):
    made = token(save(client, **{"service": "p2p", "api_key": ""} | config))
    return client.get(f"/{made}/stream/{type_}/{id_}.json").json()["streams"]


def test_no_key_and_no_debrid_service(make_client, network):
    client = make_client(update_check=False)
    found = streams(client, MOVIE)
    assert [s["infoHash"] for s in found] == [FILM_4K, FILM_HD]
    assert found[0]["name"] == "[P2P] ReDalia 2160p"
    assert "url" not in found[0]
    assert f"dht:{FILM_4K}" in found[0]["sources"]
    assert found[0]["sources"][0].startswith("tracker:udp://")
    assert {r.url.host for r in network.requests} == {"v3-cinemeta.strem.io"}


def test_seeders_are_shown(client, sharing):
    sharing.update({FILM_4K: 12, FILM_HD: 0})
    found = streams(client, MOVIE)
    assert "👤 12" in found[0]["description"]
    assert "👤 0" in found[1]["description"]
    streams(client, MOVIE)
    assert sharing.asked == [(FILM_4K, FILM_HD)]  # remembered for a while


def test_releases_nobody_shares_go_last(client, sharing):
    sharing.update({FILM_4K: 0, FILM_HD: 1})
    assert [s["infoHash"] for s in streams(client, MOVIE)] == [FILM_HD, FILM_4K]
    # also when there is no room for all of them
    assert [s["infoHash"] for s in streams(client, MOVIE, max_results=1)] == [FILM_HD]


def test_more_seeders_do_not_beat_quality(client, sharing):
    sharing.update({FILM_4K: 1, FILM_HD: 500})
    assert [s["infoHash"] for s in streams(client, MOVIE)] == [FILM_4K, FILM_HD]


def test_an_unknown_count_is_not_a_zero(client, sharing):
    sharing[FILM_HD] = 3
    assert [s["infoHash"] for s in streams(client, MOVIE)] == [FILM_4K, FILM_HD]


def test_the_list_does_not_need_the_trackers(client, sharing):
    for _ in range(2):
        assert "👤" not in streams(client, MOVIE)[0]["description"]
    assert len(sharing.asked) == 2  # no answer is not remembered


def test_packs_are_left_out(client):
    # Stremio would open their largest file, whatever episode it is
    assert [s["infoHash"] for s in streams(client, f"{SERIES}:1:3", "series")] == [EPISODE]
    for episode in ("1:1", "1:5", "2:1"):
        assert streams(client, f"{SERIES}:{episode}", "series") == []


@pytest.mark.parametrize(
    ("name", "playable"),
    [("Taken.2008.1080p.ITA.mkv", True), ("Taken 1, 2, 3 (2008-2014) ITA", False)],
)
def test_collections_are_left_out(name, playable):
    assert is_playable(Torrent("a" * 40, MOVIE, name, 1), series=False) is playable


def test_choices_still_apply(client):
    assert [s["infoHash"] for s in streams(client, MOVIE, max_size_gb=10)] == [FILM_HD]
    assert [s["infoHash"] for s in streams(client, MOVIE, resolutions=["2160p"])] == [FILM_4K]


def test_manifest_warns_about_p2p(client):
    for service, warned in (("p2p", True), ("torbox", None)):
        url = (
            f"/{token(save(client, service=service))}/manifest.json" if warned else "/manifest.json"
        )
        assert client.get(url).json()["behaviorHints"].get("p2p") is warned


def test_a_key_typed_by_mistake_is_dropped():
    assert UserConfig(service="p2p", api_key="secret").api_key == ""


def test_switching_to_debrid_needs_a_key(client):
    first = token(save(client, service="p2p", api_key=""))
    assert save(client, previous=first, api_key="", service="torbox").status_code == 400


def test_there_is_nothing_to_play_through_the_instance(client):
    made = token(save(client, service="p2p", api_key=""))
    for infohash in (FILM_4K, SEASON, COMPLETE):
        assert client.get(f"/{made}/play/movie/{MOVIE}/{infohash}").status_code == 404


def test_users_are_told_apart_without_a_key(make_client):
    client = make_client(metrics_enabled=True, rate_limit=2)
    first, second = (token(save(client, service="p2p", api_key="")) for _ in range(2))
    urls = [f"/{t}/manifest.json" for t in (first, second, first)]
    # links are free to make, so the limit is on the address
    assert [client.get(url).status_code for url in urls] == [200, 200, 429]
    assert "redalia_active_accounts 2\n" in client.get("/metrics").text


def test_preview(client):
    cards = client.post("/api/preview", json={"preset": "classic", "service": "p2p"}).json()
    assert cards[0]["name"] == "[P2P] ReDalia 2160p"
