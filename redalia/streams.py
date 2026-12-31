"""From a Stremio request to a list of results, and from a click to a link."""

import asyncio
import logging
from dataclasses import dataclass, replace
from urllib.parse import quote
from weakref import WeakValueDictionary

import httpx

from redalia import p2p, seeders
from redalia.cache import TTLCache
from redalia.catalogue import Catalogue, Torrent
from redalia.config import UserConfig
from redalia.debrid import SERVICES, Availability, Wanted, answer, connect
from redalia.episodes import File, pack_of
from redalia.formatter import Card
from redalia.metadata import Media, Metadata, Title
from redalia.releases import (
    CAM,
    OTHER_RESOLUTION,
    Tags,
    guess_title,
    merge_tags,
    resolution_rank,
)
from redalia.settings import Settings

log = logging.getLogger("redalia.streams")

MAX_CANDIDATES = 100  # releases checked on the debrid service for each request
LIBRARY_TTL = 60  # Real-Debrid and AllDebrid libraries change as people click
LINK_TTL = 3600
SEEDERS_TTL = 300
MAX_AVAILABILITY = 500  # answers kept: each may list the files of a hundred packs


def service_labels(service: str) -> tuple[str, str]:
    """Short and full name, as shown in the results."""
    if service == p2p.SERVICE:
        return p2p.SHORT, p2p.NAME
    return SERVICES[service].short, SERVICES[service].name


@dataclass
class _Result:
    torrent: Torrent
    tags: Tags
    cached: bool | None
    file: File | None

    @property
    def size(self) -> int:
        return (self.file.size if self.file else 0) or self.torrent.size

    def is_whole_pack(self, media: Media) -> bool:
        return media.type == "series" and self.torrent.is_pack and self.file is None


def _wanted(infohash: str, torrent: Torrent | None, media: Media, title: Title | None) -> Wanted:
    """The same for the list and for the link, so that both mean the same file."""
    wanted = Wanted(infohash, media.season, media.episode, media.special)
    if torrent is None:  # gone from Dalia since the list was shown
        return wanted
    if media.season is None:
        return replace(wanted, release=torrent.name, year=title.year if title else "")
    seasons = title.seasons if title else {}
    pack = pack_of(
        torrent.name, torrent.season, torrent.episode, torrent.episode_end, media.season, seasons
    )
    return replace(wanted, special=media.special and not torrent.is_pack, pack=pack)


class Streams:
    def __init__(
        self, settings: Settings, catalogue: Catalogue, metadata: Metadata, http: httpx.AsyncClient
    ):
        self._settings = settings
        self._catalogue = catalogue
        self._metadata = metadata
        self._http = http
        self._availability = {
            "torbox": TTLCache(settings.cache_ttl, MAX_AVAILABILITY),
            "realdebrid": TTLCache(min(LIBRARY_TTL, settings.cache_ttl), MAX_AVAILABILITY),
            "alldebrid": TTLCache(min(LIBRARY_TTL, settings.cache_ttl), MAX_AVAILABILITY),
        }
        self._links = TTLCache(LINK_TTL)
        self._opening: WeakValueDictionary[tuple[str, str], asyncio.Lock] = WeakValueDictionary()
        self._seeders = TTLCache(SEEDERS_TTL)

    async def find(
        self, config: UserConfig, type_: str, raw_id: str, base_url: str, ip: str = ""
    ) -> list[dict]:
        """``base_url`` is the user's own: play links are built on it."""
        media = await self._metadata.resolve_id(type_, raw_id)
        if media is None:
            return []
        without_debrid = config.service == p2p.SERVICE
        torrents = await self._candidates(media)
        if without_debrid:
            torrents = [t for t in torrents if p2p.is_playable(t, media.type == "series")]
        candidates = self._rank(torrents, config)[:MAX_CANDIDATES]
        if not candidates:
            return []
        if without_debrid:
            results, title = candidates, await self._metadata.title(media)
        else:
            results, title = await self._available(candidates, config, media, ip)

        limit_bytes = config.max_size_gb * 1024**3
        if limit_bytes:
            # the size of a whole pack says nothing about the episode inside it
            results = [r for r in results if r.is_whole_pack(media) or r.size <= limit_bytes]
        results = self._rank_results(results, config, media)
        sharing = await self._sharing(results) if without_debrid else {}
        # Nobody seems to share these: they go last. No answer is not a zero.
        results.sort(key=lambda r: sharing.get(r.torrent.infohash) == 0)
        results = results[: min(config.max_results, self._settings.max_results)]
        name, description = config.templates()
        short, service = service_labels(config.service)

        play_url = f"{base_url}/play/{type_}/{quote(raw_id, safe=':')}"
        streams = []
        for r in results:
            card = Card(
                addon=self._settings.addon_name,
                service=short,
                service_name=service,
                cached=r.cached,
                title=title.name if title else guess_title(r.torrent.name),
                year=title.year if title and media.type == "movie" else "",
                season=media.season,
                episode=media.episode,
                release=r.torrent.name,
                tags=r.tags,
                size=r.size,
                is_whole_pack=r.is_whole_pack(media),
                filename=r.file.name if r.file else "",
                seeders=sharing.get(r.torrent.infohash),
            ).values()
            hints = {"bingeGroup": f"redalia-{config.service}-{r.tags.resolution or 'other'}"}
            if r.file:
                hints["filename"] = card["filename"]
                hints["videoSize"] = r.file.size
            streams.append(
                {
                    # no "title": Stremio treats it as an alias of "description" and
                    # rejects the whole answer when both are there
                    "name": name.render(card),
                    "description": description.render(card),
                    **(
                        p2p.source(r.torrent.infohash)
                        if without_debrid
                        else {"url": f"{play_url}/{r.torrent.infohash}"}
                    ),
                    "behaviorHints": hints,
                }
            )
        return streams

    async def _sharing(self, results: list[_Result]) -> dict[str, int]:
        """How many people share each release, for those that a tracker answers about."""
        hashes = tuple(r.torrent.infohash for r in results)
        found = await self._seeders.get(hashes, lambda: seeders.count(p2p.TRACKERS, hashes))
        if not found:
            self._seeders.forget(hashes)  # ask again next time
        return found

    async def _available(
        self, candidates: list[_Result], config: UserConfig, media: Media, ip: str
    ) -> tuple[list[_Result], Title | None]:
        """What the debrid service can play, with the file inside when it tells."""
        hashes = [c.torrent.infohash for c in candidates]
        debrid = connect(config.service, config.api_key, self._http, ip)
        available, title = await asyncio.gather(
            self._availability[config.service].get(
                (config.account, tuple(hashes)), lambda: answer(debrid.availability(hashes))
            ),
            self._metadata.title(media),
        )

        results = []
        for candidate in candidates:
            torrent = candidate.torrent
            state = available.get(torrent.infohash, Availability(cached=False))
            if state.cached is False and not config.uncached:
                continue
            file = None
            if state.files:
                file = _wanted(torrent.infohash, torrent, media, title).find(state.files)
                if file is None:
                    continue  # cached, but this episode is not in it
            tags = merge_tags(torrent.name, file.name if file else "")
            results.append(_Result(torrent, tags, state.cached, file))
        return results, title

    async def play(
        self, config: UserConfig, type_: str, raw_id: str, infohash: str, ip: str = ""
    ) -> str | None:
        """A direct link, or None when the request makes no sense."""
        if config.service == p2p.SERVICE:
            return None  # Stremio plays those by itself
        media = await self._metadata.resolve_id(type_, raw_id)
        if media is None:
            return None
        torrent = await self._catalogue.torrent(infohash)
        title = await self._metadata.title(media)
        wanted = _wanted(infohash, torrent, media, title)
        debrid = connect(config.service, config.api_key, self._http, ip)

        async def load() -> str:
            # One at a time for each torrent of an account: an attempt that fails removes the
            # torrent it added, and must not take it away from another one.
            lock = self._opening.setdefault((config.account, infohash), asyncio.Lock())
            async with lock:
                return await answer(debrid.link(wanted, config.uncached))

        # Players open the same address many times: seeking must not start over.
        return await self._links.get((config.account, wanted), load)

    async def _candidates(self, media: Media) -> list[Torrent]:
        if media.type == "movie":
            return await self._catalogue.movie(media.imdb_id)
        return await self._catalogue.episode(media.imdb_id, media.season, media.episode)

    def _rank(self, torrents: list[Torrent], config: UserConfig) -> list[_Result]:
        results = [_Result(t, merge_tags(t.name), None, None) for t in torrents]
        if config.resolutions:
            allowed = set(config.resolutions)
            results = [r for r in results if (r.tags.resolution or OTHER_RESOLUTION) in allowed]
        results.sort(
            key=lambda r: (r.tags.source != CAM, resolution_rank(r.tags.resolution), r.size),
            reverse=True,
        )
        return results

    @staticmethod
    def _rank_results(results: list[_Result], config: UserConfig, media: Media) -> list[_Result]:
        """Ready to play first, then as the user likes, with cinema recordings last."""
        readiness = {True: 2, None: 1, False: 0}

        def key(r: _Result) -> tuple:
            size = 0 if r.is_whole_pack(media) else r.size
            quality = resolution_rank(r.tags.resolution)
            order = (size, quality) if config.sort == "size" else (quality, size)
            return (readiness[r.cached], r.tags.source != CAM, *order)

        return sorted(results, key=key, reverse=True)
