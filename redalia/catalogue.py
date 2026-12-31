"""The local copy of Dalia: download, refresh and queries."""

import asyncio
import json
import logging
import os
import re
import shutil
import sqlite3
from collections.abc import Iterable
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import httpx

from redalia.episodes import covers_season

log = logging.getLogger("redalia.catalogue")

_COLUMNS = "infohash, imdb_id, name, size_bytes, season, episode, episode_end"
_RETRY_SECONDS = 60
MAX_BYTES = 500 * 2**20  # Dalia is about 30 MB: more than this is not Dalia
# Dalia does not say what is a series: a title is one if any of its releases has a season.
_IS_SHOW = "imdb_id IN (SELECT imdb_id FROM torrents WHERE season IS NOT NULL)"


@dataclass(frozen=True)
class Torrent:
    infohash: str
    imdb_id: str
    name: str
    size: int
    season: int | None = None
    episode: int | None = None
    episode_end: int | None = None

    @property
    def is_pack(self) -> bool:
        return self.episode is None or (self.episode_end or self.episode) != self.episode


class CatalogueError(Exception):
    """The downloaded file is not a usable Dalia database."""


class Catalogue:
    def __init__(self, source: str, data_dir: Path, http: httpx.AsyncClient):
        self.source = source
        self.path = data_dir / "dalia.db"
        self._state_path = data_dir / "dalia.json"
        self._http = http
        self.stats: dict = {}
        if self.path.exists():
            try:
                self.stats = _stats(self.path)
            except sqlite3.Error:
                log.warning("the local copy of Dalia is damaged, downloading it again")

    @property
    def ready(self) -> bool:
        return bool(self.stats)

    @property
    def updated_at(self) -> datetime:
        """When this copy of Dalia was put in place."""
        try:
            return datetime.fromtimestamp(int(self.path.stat().st_mtime), UTC)
        except OSError:
            return datetime.now(UTC)

    # --- refresh ---------------------------------------------------------------------

    async def keep_updated(self, interval: float) -> None:
        while True:
            try:
                await self.refresh()
            except Exception as exc:  # the loop must outlive any failure
                log.warning("Dalia refresh failed, keeping the current copy: %r", exc)
            await asyncio.sleep(interval if self.ready else _RETRY_SECONDS)

    async def refresh(self) -> bool:
        """Fetch Dalia if it changed. Returns True when a new copy is in place."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        known = self._saved_version() if self.ready else None
        try:
            if self.source.startswith(("http://", "https://")):
                version = await self._download(tmp, known)
            else:
                version = await asyncio.to_thread(_copy, Path(self.source), tmp, known)
            if version is None:
                return False
            stats = await asyncio.to_thread(_prepare, tmp)
            os.replace(tmp, self.path)
        finally:
            tmp.unlink(missing_ok=True)
        self.stats = stats
        self._state_path.write_text(json.dumps({"source": self.source, "version": version}))
        log.info("Dalia updated: %(torrents)d torrents, %(titles)d titles", stats)
        return True

    def _saved_version(self) -> str | None:
        try:
            state = json.loads(self._state_path.read_text())
            return state["version"] if state["source"] == self.source else None
        except (OSError, ValueError, KeyError, TypeError):
            return None

    async def _download(self, tmp: Path, known: str | None) -> str | None:
        headers = {"If-None-Match": known} if known else {}
        async with self._http.stream(
            "GET", self.source, headers=headers, timeout=60, follow_redirects=True
        ) as response:
            if response.status_code == httpx.codes.NOT_MODIFIED:
                return None
            response.raise_for_status()
            size = 0
            with tmp.open("wb") as out:
                async for chunk in response.aiter_bytes():
                    size += len(chunk)
                    if size > MAX_BYTES:
                        raise CatalogueError("the download is too large")
                    out.write(chunk)
            return response.headers.get("etag", "")

    # --- queries ---------------------------------------------------------------------

    async def movie(self, imdb_id: str) -> list[Torrent]:
        return await self._query("WHERE imdb_id = ?", (imdb_id,))

    async def episode(self, imdb_id: str, season: int, episode: int) -> list[Torrent]:
        """Releases of an episode, and the packs that may contain it."""
        found = await self._query(
            """WHERE imdb_id = ? AND (season IS NULL OR season = ?)
               AND (episode IS NULL OR ? BETWEEN episode AND coalesce(episode_end, episode))""",
            (imdb_id, season, episode),
        )
        return [t for t in found if t.season is not None or covers_season(t.name, season)]

    async def torrent(self, infohash: str) -> Torrent | None:
        found = await self._query("WHERE infohash = ?", (infohash,))
        return found[0] if found else None

    async def search(
        self,
        text: str = "",
        imdb_id: str = "",
        season: int | None = None,
        episode: int | None = None,
        limit: int = 200,
        shows: bool | None = None,
    ) -> list[Torrent]:
        """Free search by words in the release name and/or IMDb id.

        ``shows`` keeps only series (True) or only films (False).
        """
        where, params = [], []
        words = re.findall(r"[^\W_]+", text)
        if words:
            where.append("rowid IN (SELECT rowid FROM names WHERE names MATCH ?)")
            params.append(" ".join(f'"{word}"' for word in words))
        if imdb_id:
            where.append("imdb_id = ?")
            params.append(imdb_id)
        if not where:
            return []
        if season is not None:
            where.append("(season IS NULL OR season = ?)")
            params.append(season)
        if episode is not None:
            where.append(
                "(episode IS NULL OR ? BETWEEN episode AND coalesce(episode_end, episode))"
            )
            params.append(episode)
        if shows is not None:
            where.append(_IS_SHOW if shows else f"NOT {_IS_SHOW}")
        sql = f"WHERE {' AND '.join(where)} ORDER BY size_bytes DESC LIMIT ?"
        found = await self._query(sql, (*params, limit))
        if season is None:
            return found
        return [t for t in found if t.season is not None or covers_season(t.name, season)]

    async def latest(self, limit: int, shows: bool | None = None) -> list[Torrent]:
        """The last rows of Dalia: not the newest releases, because it has no dates."""
        where = {None: "", True: f"WHERE {_IS_SHOW}", False: f"WHERE NOT {_IS_SHOW}"}[shows]
        return await self._query(f"{where} ORDER BY rowid DESC LIMIT ?", (limit,))

    async def shows_among(self, imdb_ids: Iterable[str]) -> set[str]:
        """Which of these titles are series: those with a release that has a season."""
        ids = json.dumps(sorted(set(imdb_ids)))
        found = await self._query(
            f"WHERE imdb_id IN (SELECT value FROM json_each(?)) AND {_IS_SHOW} GROUP BY imdb_id",  # noqa: S608
            (ids,),
        )
        return {t.imdb_id for t in found}

    async def _query(self, where: str, params: tuple) -> list[Torrent]:
        if not self.ready:
            return []

        def run() -> list[Torrent]:
            with closing(_open(self.path)) as con:
                # `where` is built from constants above; values are always bound.
                rows = con.execute(f"SELECT {_COLUMNS} FROM torrents {where}", params)  # noqa: S608
                return [Torrent(*row) for row in rows]

        return await asyncio.to_thread(run)


def _open(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"{path.absolute().as_uri()}?mode=ro", uri=True)


def _copy(source: Path, tmp: Path, known: str | None) -> str | None:
    stat = source.stat()
    version = f"{stat.st_mtime_ns}-{stat.st_size}"
    if version == known:
        return None
    shutil.copyfile(source, tmp)
    return version


def _stats(path: Path) -> dict:
    with closing(_open(path)) as con:
        con.execute("SELECT rowid FROM names LIMIT 1")  # fails if the index is missing
        torrents, titles = con.execute(
            "SELECT count(*), count(DISTINCT imdb_id) FROM torrents"
        ).fetchone()
    return {"torrents": torrents, "titles": titles} if torrents else {}


def _prepare(tmp: Path) -> dict:
    """Check a new copy and add the index used by the text search."""
    try:
        with closing(sqlite3.connect(tmp)) as con:
            if con.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise CatalogueError("the database is corrupt")
            con.execute(f"SELECT {_COLUMNS} FROM torrents LIMIT 1")  # noqa: S608 - constant
            con.execute("DROP TABLE IF EXISTS names")
            con.execute(
                "CREATE VIRTUAL TABLE names USING fts5(name, content='torrents', detail='column')"
            )
            con.execute("INSERT INTO names(names) VALUES ('rebuild')")
            con.commit()
        stats = _stats(tmp)
    except sqlite3.Error as exc:
        raise CatalogueError(f"not a Dalia database: {exc}") from exc
    if not stats:
        raise CatalogueError("the database is empty")
    return stats
