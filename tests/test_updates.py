import time

import httpx
import pytest

from redalia import __version__

LATEST = "api.github.com/repos/muntalgk/ReDalia/releases/latest"


def shown(client, network):
    """What the page is told, once the check in the background is over."""
    deadline = time.monotonic() + 5
    while not network.calls("GET", LATEST) and time.monotonic() < deadline:
        time.sleep(0.01)
    assert network.calls("GET", LATEST)
    time.sleep(0.05)
    return client.get("/api/options").json()["update"]


@pytest.mark.parametrize(
    ("tag", "expected"),
    [
        ("v999.0.0", "999.0.0"),
        ("v0.10000.0", "0.10000.0"),  # numbers, not text
        (f"v{__version__}", ""),
        ("v0.0.1", ""),
        ("nightly", ""),
    ],
)
def test_only_a_newer_release_is_announced(make_client, network, tag, expected):
    network.on("GET", LATEST, {"tag_name": tag})
    assert shown(make_client(), network) == expected


def refuse(_request):
    raise httpx.ConnectError("no network")


@pytest.mark.parametrize(
    ("answer", "status"),
    [({"message": "Not Found"}, 404), ({"message": "rate limit"}, 403), ([], 200), (refuse, 200)],
)
def test_the_page_works_without_an_answer(make_client, network, answer, status):
    network.on("GET", LATEST, answer, status)
    assert shown(make_client(), network) == ""


def test_the_check_can_be_turned_off(make_client, network):
    network.on("GET", LATEST, {"tag_name": "v999.0.0"})
    client = make_client(update_check=False)
    time.sleep(0.05)
    assert client.get("/api/options").json()["update"] == ""
    assert not network.calls("GET", LATEST)
