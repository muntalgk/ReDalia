"""Real-Debrid client. API reference: https://api.real-debrid.com

Real-Debrid no longer tells whether a torrent is cached (``instantAvailability`` is
disabled). Only what is already in the user's own library is certain: for the rest, the
answer comes when the torrent is added.
"""

import asyncio
import contextlib
from typing import Any

import httpx

from redalia.debrid.base import Availability, Debrid, DebridError, Problem, Wanted
from redalia.episodes import File

_PROBLEMS = {  # numeric codes from the API reference
    8: Problem.INVALID_KEY,
    9: Problem.INVALID_KEY,
    14: Problem.INVALID_KEY,
    15: Problem.INVALID_KEY,
    18: Problem.LIMIT,
    20: Problem.INVALID_KEY,
    21: Problem.LIMIT,
    22: Problem.BLOCKED,
    23: Problem.LIMIT,
    29: Problem.LIMIT,
    34: Problem.LIMIT,
    35: Problem.BLOCKED,
    36: Problem.LIMIT,
}
_FAILED = {"magnet_error", "error", "virus", "dead"}
_IN_PROGRESS = {"queued", "downloading", "compressing", "uploading"}


class RealDebrid(Debrid):
    name = "Real-Debrid"
    short = "RD"
    api = "https://api.real-debrid.com/rest/1.0"

    page_size = 2500
    max_pages = 20
    poll_seconds = 1.0
    poll_times = 5

    async def _call(self, method: str, path: str, **kwargs) -> Any:
        return (await self._ask(method, path, **kwargs))[0]

    async def _ask(self, method: str, path: str, **kwargs) -> tuple[Any, httpx.Headers]:
        if self._ip and method == "POST":
            kwargs["data"] = {**kwargs.get("data", {}), "ip": self._ip}
        response = await self._send(method, path, **kwargs)
        try:
            payload = response.json() if response.content else None
        except ValueError:
            payload = None
        if response.is_error:
            error = payload if isinstance(payload, dict) else {}
            detail = str(error.get("error") or f"HTTP {response.status_code}")
            raise DebridError(_PROBLEMS.get(error.get("error_code"), Problem.ERROR), detail)
        return payload, response.headers

    async def check_account(self) -> None:
        user = await self._call("GET", "/user")
        if not user or user.get("type") != "premium":
            raise DebridError(Problem.INVALID_KEY, "free account")

    async def availability(self, infohashes: list[str]) -> dict[str, Availability]:
        owned = {
            t["hash"].lower() for t in (await self._library())[0] if t["status"] == "downloaded"
        }
        return {h: Availability(True if h in owned else None) for h in infohashes}

    async def link(self, wanted: Wanted, add_uncached: bool) -> str:
        library, is_whole = await self._library()
        for torrent in library:
            if torrent["hash"].lower() != wanted.infohash:
                continue
            if torrent["status"] in _IN_PROGRESS | {"downloaded"}:
                info = await self._info(torrent["id"])
                # it may hold other files only: in that case the torrent is added again
                if wanted.pick(_files(info)).id in _selected(info):
                    if info["status"] != "downloaded":
                        raise DebridError(Problem.DOWNLOADING)
                    if url := await self._unrestrict(info, wanted):
                        return url

        added = await self._call("POST", "/torrents/addMagnet", data={"magnet": wanted.magnet})
        torrent_id, keep = added["id"], False
        try:
            info = await self._wait(torrent_id, {"waiting_files_selection", "downloaded"})
            if info["status"] == "magnet_conversion":
                # no files to choose from yet: kept, it would wait forever for a choice
                raise DebridError(Problem.NOT_CACHED, "no metadata yet")
            if info["status"] == "waiting_files_selection":
                file = wanted.pick(_files(info))
                await self._call(
                    "POST", f"/torrents/selectFiles/{torrent_id}", data={"files": str(file.id)}
                )
                info = await self._wait(torrent_id, {"downloaded"})
            if info["status"] == "downloaded":
                keep = True
                if url := await self._unrestrict(info, wanted):
                    return url
                raise DebridError(Problem.ERROR, "no link for the chosen file")
            keep = add_uncached
            raise DebridError(Problem.DOWNLOADING if add_uncached else Problem.NOT_CACHED)
        finally:
            # Leave no trace of a failed attempt, but never touch what was there before.
            if not keep and is_whole and torrent_id not in {t["id"] for t in library}:
                await self._discard(torrent_id)

    async def _library(self) -> tuple[list[dict], bool]:
        """The torrents of the account, and whether they are all of them."""
        found: dict[str, dict] = {}
        for page in range(1, self.max_pages + 1):
            params = {"page": page, "limit": self.page_size}
            torrents, headers = await self._ask("GET", "/torrents", params=params)
            found.update((t["id"], t) for t in torrents or [])
            total = headers.get("x-total-count", "")
            if total.isdigit() and len(found) >= int(total):
                return list(found.values()), True
            if len(torrents or []) < self.page_size:
                return list(found.values()), not total.isdigit()
        return list(found.values()), False

    async def _info(self, torrent_id: str) -> dict:
        info = await self._call("GET", f"/torrents/info/{torrent_id}")
        if info["status"] in _FAILED:
            raise DebridError(Problem.ERROR, f"torrent status {info['status']}")
        return info

    async def _wait(self, torrent_id: str, statuses: set[str]) -> dict:
        """The torrent as soon as it reaches one of ``statuses``, or as it is in the end."""
        info = await self._info(torrent_id)
        for _ in range(self.poll_times):
            if info["status"] in statuses:
                break
            await asyncio.sleep(self.poll_seconds)
            info = await self._info(torrent_id)
        return info

    async def _unrestrict(self, info: dict, wanted: Wanted) -> str | None:
        selected, links = _selected(info), info.get("links") or []
        file = wanted.pick(_files(info))
        # one link per selected file, in order; otherwise they were packed in an archive
        if len(links) != len(selected) or file.id not in selected:
            return None
        link = links[selected.index(file.id)]
        answer = await self._call("POST", "/unrestrict/link", data={"link": link})
        return answer["download"]

    async def _discard(self, torrent_id: str) -> None:
        with contextlib.suppress(DebridError):
            await self._call("DELETE", f"/torrents/delete/{torrent_id}")


def _files(info: dict) -> list[File]:
    return [
        File(f["id"], f.get("path") or "", f.get("bytes") or 0) for f in info.get("files") or []
    ]


def _selected(info: dict) -> list[int]:
    return [f["id"] for f in info.get("files") or [] if f.get("selected")]
