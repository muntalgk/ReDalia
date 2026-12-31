"""AllDebrid client. API reference: https://docs.alldebrid.com

Like Real-Debrid, AllDebrid does not tell in advance whether a torrent is cached: adding it
answers at once with ``ready``. It mails the user to confirm each new place a key is used from.
"""

import asyncio
import contextlib
from collections.abc import Iterator
from typing import Any

from redalia.debrid.base import Availability, Debrid, DebridError, Problem, Wanted
from redalia.episodes import File

_PROBLEMS = {
    "AUTH_MISSING_APIKEY": Problem.INVALID_KEY,
    "AUTH_BAD_APIKEY": Problem.INVALID_KEY,
    "AUTH_USER_BANNED": Problem.INVALID_KEY,
    "AUTH_BLOCKED": Problem.NEW_DEVICE,
    "MUST_BE_PREMIUM": Problem.INVALID_KEY,
    "MAGNET_MUST_BE_PREMIUM": Problem.INVALID_KEY,
    "FREE_TRIAL_LIMIT_REACHED": Problem.LIMIT,
    "MAGNET_TOO_MANY": Problem.LIMIT,
    "MAGNET_TOO_MANY_ACTIVE": Problem.LIMIT,
    "LINK_HOST_LIMIT_REACHED": Problem.LIMIT,
    "LINK_TOO_MANY_DOWNLOADS": Problem.LIMIT,
    "NO_SERVER": Problem.BLOCKED,
    "MAGNET_NO_SERVER": Problem.BLOCKED,
}
_READY = 4  # below: queued, downloading, moving; above: failed or expired
_DELAYED_READY, _DELAYED_FAILED = 2, 3


class AllDebrid(Debrid):
    name = "AllDebrid"
    short = "AD"
    api = "https://api.alldebrid.com"

    poll_seconds = 5.0  # the least the API reference allows
    poll_times = 3

    async def _call(self, method: str, path: str, **kwargs) -> Any:
        response = await self._send(method, path, **kwargs)
        try:
            payload = response.json()
        except ValueError:
            payload = None
        if response.status_code == 429:
            raise DebridError(Problem.LIMIT, "HTTP 429")
        if not isinstance(payload, dict):
            raise DebridError(Problem.ERROR, f"HTTP {response.status_code}")
        if response.is_error or payload.get("status") != "success":
            _fail(payload.get("error"), f"HTTP {response.status_code}")
        return payload.get("data") or {}

    async def check_account(self) -> None:
        user = (await self._call("GET", "/v4/user")).get("user") or {}
        if not user.get("isPremium") and not user.get("isTrial"):
            raise DebridError(Problem.INVALID_KEY, "free account")

    async def availability(self, infohashes: list[str]) -> dict[str, Availability]:
        owned = {_hash(m) for m in await self._library() if m.get("statusCode") == _READY}
        return {h: Availability(True if h in owned else None) for h in infohashes}

    async def link(self, wanted: Wanted, add_uncached: bool) -> str:
        library = await self._library()
        for magnet in library:
            if _hash(magnet) == wanted.infohash and magnet["statusCode"] <= _READY:
                if magnet["statusCode"] < _READY:
                    raise DebridError(Problem.DOWNLOADING)
                return await self._unlock(magnet["id"], wanted)

        added = await self._call("POST", "/v4/magnet/upload", data={"magnets[]": wanted.magnet})
        magnet = _only(added)
        keep = False
        try:
            if magnet.get("ready"):
                url = await self._unlock(magnet["id"], wanted)
                keep = True
                return url
            keep = add_uncached
            raise DebridError(Problem.DOWNLOADING if add_uncached else Problem.NOT_CACHED)
        except DebridError as exc:
            # a link still being made: the next click goes on from here
            keep = keep or exc.problem is Problem.DOWNLOADING
            raise
        finally:
            # Leave no trace of a failed attempt, but never touch what was there before.
            if not keep and magnet["id"] not in {m["id"] for m in library}:
                await self._discard(magnet["id"])

    async def _library(self) -> list[dict]:
        return (await self._call("GET", "/v4.1/magnet/status")).get("magnets") or []

    async def _unlock(self, magnet_id: int, wanted: Wanted) -> str:
        answer = await self._call("POST", "/v4/magnet/files", data={"id[]": magnet_id})
        found = list(_walk(_only(answer).get("files") or []))
        file = wanted.pick([File(i, path, size) for i, (path, size, _) in enumerate(found)])
        unlocked = await self._call("POST", "/v4/link/unlock", data={"link": found[file.id][2]})
        url = unlocked.get("link") or await self._delayed(unlocked.get("delayed"))
        if not url.startswith("https://"):
            raise DebridError(Problem.ERROR, "no link in the answer")
        return url

    async def _delayed(self, delayed_id: int | None) -> str:
        """Some links take a while to be made."""
        if not delayed_id:
            return ""
        for _ in range(self.poll_times):
            await asyncio.sleep(self.poll_seconds)
            answer = await self._call("POST", "/v4/link/delayed", data={"id": delayed_id})
            if answer.get("status") == _DELAYED_READY:
                return answer.get("link") or ""
            if answer.get("status") == _DELAYED_FAILED:
                return ""
        raise DebridError(Problem.DOWNLOADING, "link not made yet")

    async def _discard(self, magnet_id: int) -> None:
        with contextlib.suppress(DebridError):
            await self._call("POST", "/v4/magnet/delete", data={"id": magnet_id})


def _fail(error: Any, detail: str = "") -> None:
    # only the code: the message may hold the address of the account
    code = str((error or {}).get("code") or detail) if isinstance(error, dict | None) else detail
    raise DebridError(_PROBLEMS.get(code, Problem.ERROR), code)


def _only(data: dict) -> dict:
    """The one magnet asked about, which can fail on its own inside a good answer."""
    magnet = (data.get("magnets") or [{}])[0]
    if magnet.get("error") or not magnet.get("id"):
        _fail(magnet.get("error"), "no magnet in the answer")
    return magnet


def _hash(magnet: dict) -> str:
    return str(magnet.get("hash") or "").lower()


def _walk(nodes: list[dict], folder: str = "") -> Iterator[tuple[str, int, str]]:
    """Path, size and link of each file of a tree: ``e`` holds what is inside a folder."""
    for node in nodes:
        path = f"{folder}/{node['n']}" if folder else node["n"]
        if "e" in node:
            yield from _walk(node["e"], path)
        elif node.get("l"):
            yield path, node.get("s") or 0, node["l"]
