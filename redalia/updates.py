"""Tells whoever hosts an instance that a new release is out."""

import asyncio
import logging
import re

import httpx

log = logging.getLogger("redalia.updates")

LATEST_RELEASE = "https://api.github.com/repos/muntalgk/ReDalia/releases/latest"
_CHECK_SECONDS = 24 * 3600
_RETRY_SECONDS = 3600


class Updates:
    def __init__(self, current: str, http: httpx.AsyncClient):
        self.available = ""  # the newer version, without the "v" of its tag
        self._current = current
        self._http = http

    async def keep_checking(self) -> None:
        while True:
            try:
                await self.check()
                delay = _CHECK_SECONDS
            except Exception as exc:  # the loop must outlive any failure
                log.info("could not check for a new release: %r", exc)
                delay = _RETRY_SECONDS
            await asyncio.sleep(delay)

    async def check(self) -> None:
        response = await self._http.get(LATEST_RELEASE, follow_redirects=True)
        if response.status_code == httpx.codes.NOT_FOUND:  # nothing released yet
            self.available = ""
            return
        response.raise_for_status()
        latest = response.json()["tag_name"].removeprefix("v")
        found = latest if _is_newer(latest, self._current) else ""
        if found and found != self.available:
            log.info("ReDalia %s is out, this is %s", found, self._current)
        self.available = found


def _is_newer(latest: str, current: str) -> bool:
    a, b = _numbers(latest), _numbers(current)
    return a is not None and b is not None and a > b


def _numbers(version: str) -> tuple[int, ...] | None:
    match = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", version, re.ASCII)
    return tuple(map(int, match.groups())) if match else None
