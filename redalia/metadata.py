"""Titles from Cinemeta, and translation of Stremio ids to the ones Dalia uses."""

import csv
import re
from dataclasses import dataclass, field
from importlib.resources import files

import httpx

from redalia.cache import TTLCache

CINEMETA_URL = "https://v3-cinemeta.strem.io/meta/{type}/{id}.json"
KITSU_URL = "https://anime-kitsu.strem.fun/meta/{type}/kitsu:{id}.json"


@dataclass(frozen=True)
class Media:
    type: str  # "movie" or "series"
    imdb_id: str
    season: int | None = None
    episode: int | None = None
    special: bool = False


@dataclass(frozen=True)
class Title:
    name: str
    year: str = ""
    seasons: dict[int, int] = field(default_factory=dict)  # how many episodes each one has


def _load_specials() -> dict[tuple, Media]:
    """Stremio numbers specials as season 0; IMDb, and so Dalia, places them elsewhere."""

    def number(text: str) -> int | None:
        return int(text) if text else None

    out = {}
    table = files("redalia").joinpath("data/specials.csv").read_text(encoding="utf-8")
    for row in csv.DictReader(table.splitlines()):
        season = number(row["imdb_season"])
        out[row["id"], number(row["season"]), number(row["episode"])] = Media(
            "movie" if season is None else "series",
            row["imdb_id"],
            season,
            number(row["imdb_episode"]),
            special=True,
        )
    return out


SPECIALS = _load_specials()


def parse_id(type_: str, raw_id: str) -> Media | None:
    """``tt0111161`` or ``tt12637874:1:6``. None for anything else."""
    m = re.fullmatch(r"(tt\d{5,12})(?::(\d{1,4}):(\d{1,5}))?", raw_id)
    if not m or type_ not in ("movie", "series") or (type_ == "series") != bool(m[2]):
        return None
    if type_ == "movie":
        media = Media("movie", m[1])
    else:
        media = Media("series", m[1], int(m[2]), int(m[3]))
    return SPECIALS.get((media.imdb_id, media.season, media.episode), media)


class Metadata:
    def __init__(self, http: httpx.AsyncClient):
        self._http = http
        self._titles = TTLCache(24 * 3600)
        self._kitsu = TTLCache(6 * 3600)

    async def resolve_id(self, type_: str, raw_id: str) -> Media | None:
        if raw_id.startswith("kitsu:"):
            return await self._from_kitsu(type_, raw_id)
        return parse_id(type_, raw_id)

    async def title(self, media: Media) -> Title | None:
        """None when Cinemeta does not know it or does not answer."""

        async def load() -> Title | None:
            meta = await self._meta(CINEMETA_URL.format(type=media.type, id=media.imdb_id))
            if not meta.get("name"):
                return None
            seasons: dict[int, int] = {}
            for video in meta.get("videos") or []:
                season, episode = video.get("season"), video.get("episode")
                if isinstance(season, int) and isinstance(episode, int):
                    seasons[season] = max(episode, seasons.get(season, 0))
            return Title(meta["name"], str(meta.get("year") or "")[:4], seasons)

        try:
            return await self._titles.get((media.type, media.imdb_id), load)
        except (httpx.HTTPError, ValueError):
            return None

    async def _from_kitsu(self, type_: str, raw_id: str) -> Media | None:
        """Kitsu numbers every cour from 1, so each episode needs its own mapping."""
        m = re.fullmatch(r"kitsu:(\d{1,9})(:\d{1,5})?", raw_id)
        if not m or type_ not in ("movie", "series") or (type_ == "series") != bool(m[2]):
            return None

        async def load() -> dict[str, Media]:
            meta = await self._meta(KITSU_URL.format(type=type_, id=m[1]))
            found = {}
            for video in meta.get("videos") or []:
                if video.get("id") and video.get("imdb_id") and video.get("imdbEpisode"):
                    ref = f"{video['imdb_id']}:{video.get('imdbSeason', 1)}:{video['imdbEpisode']}"
                    if media := parse_id("series", ref):
                        found[video["id"]] = media
            if meta.get("imdb_id") and (media := parse_id("movie", meta["imdb_id"])):
                found[f"kitsu:{m[1]}"] = media
            return found

        try:
            media = (await self._kitsu.get((type_, m[1]), load)).get(raw_id)
        except (httpx.HTTPError, ValueError):
            return None
        return media

    async def _meta(self, url: str) -> dict:
        response = await self._http.get(url, timeout=4, follow_redirects=True)
        response.raise_for_status()
        data = response.json()
        meta = data.get("meta") if isinstance(data, dict) else None
        return meta if isinstance(meta, dict) else {}
