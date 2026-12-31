import logging
import re

import httpx
import pytest
from conftest import COMPLETE, EPISODE, MOVIE, SEASON, SERIES
from fastapi.testclient import TestClient

TORBOX = "api.torbox.app/v1/api"
KEY = "very-secret-key"


@pytest.fixture(autouse=True)
def torbox(network):
    user = {"success": True, "data": {"plan": 1}}
    network.on("GET", f"{TORBOX}/user/me", user)
    network.on("POST", f"{TORBOX}/torrents/checkcached", {"success": True, "data": {}})


def save(client, previous="", password="", **config):
    config = {"service": "torbox", "api_key": KEY} | config
    body = {"config": config, "previous": previous, "password": password}
    return client.post("/api/config", json=body)


def token(response):
    return response.json()["manifest_url"].split("/")[-2]


def test_pages(client):
    assert client.get("/").headers["location"] == "/configure"
    for path in ("/configure", "/some-token/configure"):
        page = client.get(path)
        assert page.status_code == 200
        assert "script-src 'self'" in page.headers["content-security-policy"]
        assets = re.findall(r"/static/(?:configure|theme)\.(?:css|js)\?v=\w+", page.text)
        assert [client.get(url).status_code for url in assets] == [200, 200, 200]
    assert client.get("/health").json()["dalia"] == {"torrents": 6, "titles": 2}


def test_manifests(client):
    empty = client.get("/manifest.json").json()
    assert empty["behaviorHints"] == {"configurable": True, "configurationRequired": True}
    response = client.get(
        save(client).json()["manifest_url"], headers={"Origin": "https://web.stremio.com"}
    )
    assert response.json()["behaviorHints"]["configurationRequired"] is False
    assert response.headers["access-control-allow-origin"] == "*"
    assert response.headers["cache-control"] == "no-store"
    assert client.get("/wrong/manifest.json").status_code == 404


def test_base_url_wins_over_the_request(make_client):
    client = make_client(base_url="https://public.example/")
    assert save(client).json()["manifest_url"].startswith("https://public.example/")


def test_editing_keeps_the_key_without_showing_it(client):
    first = token(save(client, max_results=3))
    shown = client.get(f"/{first}/config")
    assert shown.json()["max_results"] == 3
    assert "api_key" not in shown.json()
    assert KEY not in shown.text

    second = token(save(client, previous=first, api_key="", max_results=4))
    config = client.app.state.codec.decode(second)
    assert (config.api_key, config.max_results) == (KEY, 4)
    # the key of a service is never sent to the other one
    assert save(client, previous=first, api_key="", service="realdebrid").status_code == 400


def test_a_refused_key_is_not_saved(client, network):
    network.on("GET", f"{TORBOX}/user/me", {"success": False, "error": "BAD_TOKEN"}, 401)
    response = save(client)
    assert (response.status_code, response.json()["detail"]) == (400, "invalid_key")


def test_validation_errors_do_not_repeat_the_key(client):
    response = save(client, max_results=0)
    assert response.status_code == 422
    assert KEY not in response.text


def test_the_key_stays_out_of_the_logs(client, caplog):
    caplog.set_level(logging.DEBUG, logger="redalia")
    made = token(save(client))
    client.get(f"/{made}/stream/movie/{MOVIE}.json")
    assert "/{token}/stream/" in caplog.text
    assert made not in caplog.text
    assert KEY not in caplog.text


def test_password(make_client):
    client = make_client(access_password="open sesame")
    assert client.get("/api/options").json()["password_required"] is True
    assert save(client, password="nope").status_code == 403
    assert save(client, password="open sesame").status_code == 200


def test_rate_limits(make_client):
    client = make_client(rate_limit=2)
    assert [client.post("/api/preview", json={}).status_code for _ in range(3)] == [200, 200, 429]
    assert [save(client).status_code for _ in range(11)][-2:] == [200, 429]


def test_preview(client):
    cards = client.post("/api/preview", json={"preset": "classic", "service": "realdebrid"}).json()
    assert cards[0]["name"] == "[RD⚡] ReDalia 2160p"
    assert "📁 Il Dottor Dalia · S01E03" in cards[0]["description"]
    assert client.post("/api/preview", json={"name_template": "{nope}"}).status_code == 422


def test_play_rejects_strange_requests(client):
    base = f"/{token(save(client))}/play/movie/{MOVIE}"
    assert client.get(f"{base}/nothex").status_code == 404
    assert client.get(f"/{token(save(client))}/play/movie/xx/{'a' * 40}").status_code == 404


def test_zilean_api(client):
    query = {"Query": "fallout", "Season": 1, "Episode": 3}
    found = {t["info_hash"]: t for t in client.get("/dmm/filtered", params=query).json()}
    episode = found[EPISODE]
    assert episode["raw_title"] == "Fallout.S01E03.1080p.WEB-DL.ITA.ENG.H264-GRP"
    assert (episode["size"], episode["imdb_id"]) == (str(3 * 2**30), SERIES)
    assert (episode["seasons"], episode["episodes"]) == ([1], [3])
    assert len(client.get("/dmm/filtered", params={"ImdbId": MOVIE}).json()) == 2
    assert len(client.post("/dmm/search", json={"queryText": "toy story"}).json()) == 2


def test_zilean_api_can_be_turned_off(make_client):
    client = make_client(zilean_api_enabled=False)
    assert client.get("/dmm/filtered").status_code == 404


def test_zilean_api_leaves_out_packs_of_other_seasons(client):
    query = {"ImdbId": SERIES, "Season": 1}
    found = {t["info_hash"] for t in client.get("/dmm/filtered", params=query).json()}
    assert SEASON in found and COMPLETE not in found


def test_metrics_are_totals_without_names(client, make_client):
    assert client.get("/metrics").status_code == 404
    counted = make_client(metrics_enabled=True)
    assert 'route="/api/config",status="200"} 0\n' in counted.get("/metrics").text
    made = token(save(counted))
    for _ in range(2):
        counted.get(f"/{made}/manifest.json")
    text = counted.get("/metrics").text
    assert 'redalia_requests_total{route="/api/config",status="200"} 1\n' in text
    assert 'redalia_requests_total{route="/{token}/manifest.json",status="200"} 2\n' in text
    assert "redalia_active_accounts 1\n" in text
    assert made not in text
    assert KEY not in text


def test_accounts_are_noted_only_for_metrics(client, make_client):
    for instance, noted in ((client, 0), (make_client(metrics_enabled=True), 1)):
        instance.get(f"/{token(save(instance))}/manifest.json")
        assert len(instance.app.state.metrics._seen) == noted


def test_a_cookie_never_reaches_another_user(client, network):
    answer = {"success": True, "data": {"plan": 1}}
    cookie = httpx.Response(200, json=answer, headers={"set-cookie": "session=first"})
    network.on("GET", f"{TORBOX}/user/me", cookie)
    save(client, api_key="first")
    save(client, api_key="second")
    assert [r.headers.get("cookie") for r in network.calls("GET", f"{TORBOX}/user/me")] == [
        None
    ] * 2


def test_an_ipv6_network_counts_as_one_visitor(client):
    def saves(addresses):
        visitors = [TestClient(client.app, client=(ip, 1)) for ip in addresses]
        return [save(visitor).status_code for visitor in visitors]

    assert saves(f"2001:db8:1:2::{n:x}" for n in range(1, 12)) == [200] * 10 + [429]
    assert saves(["2001:db8:1:3::1"]) == [200]
    # IPv4 addresses written as IPv6 all share the same /64
    assert saves(f"::ffff:192.0.2.{n}" for n in range(1, 12)) == [200] * 11


def test_internal_errors_are_counted_and_say_nothing(make_client, monkeypatch):
    client = make_client(metrics_enabled=True)

    async def broken(*_args):
        raise RuntimeError("private detail")

    monkeypatch.setattr(client.app.state.catalogue, "search", broken)
    response = client.get("/dmm/filtered", params={"Query": "fallout"})
    assert (response.status_code, response.json()) == (500, {"detail": "internal error"})
    assert "content-security-policy" in response.headers
    assert 'route="/dmm/filtered",status="500"} 1\n' in client.get("/metrics").text


@pytest.mark.parametrize("number", ["99999999999999999999", "-1"])
def test_zilean_api_with_absurd_numbers(client, number):
    response = client.get("/dmm/filtered", params={"ImdbId": SERIES, "Season": number})
    assert (response.status_code, response.json()) == (200, [])
