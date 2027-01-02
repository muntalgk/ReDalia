"""The interface every debrid service implements."""

import asyncio
import logging
from abc import ABC, abstractmethod
from collections.abc import Awaitable
from dataclasses import dataclass, field
from enum import StrEnum

import httpx

from redalia.episodes import File, Pack, pick_file, pick_movie

log = logging.getLogger("redalia.debrid")


class Problem(StrEnum):
    """Why something cannot be played. Each one has a video in ``static/videos``."""

    INVALID_KEY = "invalid_key"
    NEW_DEVICE = "new_device"  # the service wants the user to confirm this instance
    NOT_CACHED = "not_cached"
    DOWNLOADING = "downloading"
    LIMIT = "limit"
    BLOCKED = "blocked"
    NO_FILE = "no_file"
    ERROR = "error"


class DebridError(Exception):
    def __init__(self, problem: Problem, detail: str = ""):
        super().__init__(f"{problem}: {detail}" if detail else str(problem))
        self.problem = problem


async def answer[T](call: Awaitable[T]) -> T:
    """What a client returns. An answer in an unexpected shape is a failure of the service."""
    try:
        return await call
    except (AttributeError, IndexError, KeyError, TypeError) as exc:
        log.exception("unexpected answer from the debrid service")
        raise DebridError(Problem.ERROR, "unexpected answer") from exc


@dataclass(frozen=True)
class Availability:
    cached: bool | None  # None: the service does not tell
    files: list[File] = field(default_factory=list)


@dataclass(frozen=True)
class Wanted:
    """What to play inside a torrent."""

    infohash: str
    season: int | None = None
    episode: int | None = None
    special: bool = False
    pack: Pack | None = None
    release: str = ""  # these two tell a movie from the others in a collection
    year: str = ""

    def find(self, files: list[File]) -> File | None:
        if self.season is None or self.episode is None:
            return pick_movie(files, self.release, self.year)
        return pick_file(files, self.season, self.episode, self.special, self.pack)

    def pick(self, files: list[File]) -> File:
        chosen = self.find(files)
        if chosen is None:
            # this goes to the log: never add who asked
            episode = (
                "" if self.season is None else f" for S{self.season:02}E{self.episode or 0:02}"
            )
            raise DebridError(Problem.NO_FILE, f"none fits in {self.infohash}{episode}")
        return chosen

    @property
    def magnet(self) -> str:
        return f"magnet:?xt=urn:btih:{self.infohash}"


class Debrid(ABC):
    name: str  # shown to people
    short: str  # shown in results
    api: str

    def __init__(self, api_key: str, http: httpx.AsyncClient, ip: str = ""):
        self._api_key = api_key
        self._http = http
        self._ip = ip  # the viewer's, so that the service can choose the nearest server

    @abstractmethod
    async def check_account(self) -> None:
        """Raise :class:`DebridError` unless the key belongs to a paid account."""

    @abstractmethod
    async def availability(self, infohashes: list[str]) -> dict[str, Availability]:
        """What is known about each torrent. Hashes left out are not cached."""

    @abstractmethod
    async def link(self, wanted: Wanted, add_uncached: bool) -> str:
        """A direct link to the wanted file, adding the torrent to the account if needed."""

    async def _send(self, method: str, path: str, **kwargs) -> httpx.Response:
        """One request, tried twice when that is safe. Never puts the URL in an error."""
        attempts = 2 if method == "GET" else 1
        for attempt in range(1, attempts + 1):
            try:
                response = await self._http.request(
                    method,
                    self.api + path,
                    headers={"Authorization": f"Bearer {self._api_key}"},
                    **kwargs,
                )
            except httpx.HTTPError as exc:
                if attempt == attempts:
                    raise DebridError(Problem.ERROR, type(exc).__name__) from None
            else:
                if response.status_code < 500 or attempt == attempts:
                    return response
            await asyncio.sleep(0.5)
        raise AssertionError("unreachable")
