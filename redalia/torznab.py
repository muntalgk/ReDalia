"""The Torznab feed: requests read from the query string, answers written in XML."""

import re
import xml.etree.ElementTree as ET
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
from email.utils import format_datetime
from urllib.parse import quote

from redalia.catalogue import Torrent
from redalia.releases import parse_tags

MOVIES, TV = 2000, 5000
DEFAULT_LIMIT, MAX_LIMIT = 100, 1000

_ATOM = "http://www.w3.org/2005/Atom"
_TORZNAB = "http://torznab.com/schemas/2015/feed"
# Clients look for these prefixes by name.
ET.register_namespace("atom", _ATOM)
ET.register_namespace("torznab", _TORZNAB)

_FUNCTIONS = {  # t: name in the capabilities, parameters, category
    "search": ("search", "q", None),
    "tvsearch": ("tv-search", "q,season,ep,imdbid", TV),
    "movie": ("movie-search", "q,imdbid", MOVIES),
}
_OTHER_IDS = {"tvdbid", "tmdbid", "tvmazeid", "traktid", "doubanid", "rid"}
_LANGUAGES = {
    "ITA": "Italian",
    "ENG": "English",
    "JAP": "Japanese",
    "SPA": "Spanish",
    "FRA": "French",
    "GER": "German",
    "KOR": "Korean",
}
_NOT_XML_RE = re.compile("[^\t\n\r\u0020-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]")


class TorznabError(Exception):
    """A request that cannot be answered, with its code from the Torznab specification."""

    def __init__(self, code: int, description: str):
        super().__init__(description)
        self.code = code


@dataclass(frozen=True)
class Query:
    text: str = ""
    imdb_id: str = ""
    season: int | None = None
    episode: int | None = None
    category: int | None = None  # MOVIES, TV or, when None, both
    limit: int = DEFAULT_LIMIT
    offset: int = 0
    # False when Dalia cannot have an answer, e.g. for games or for a TheTVDB id.
    answerable: bool = True

    @property
    def is_feed(self) -> bool:
        """Nothing to look for: the client is testing the feed or reading what is new."""
        return not self.text and not self.imdb_id


def parse_query(params: Mapping[str, str]) -> Query | None:
    """The search asked for, or None when the capabilities are wanted."""
    params = {name.lower(): value.strip() for name, value in params.items()}
    function = params.get("t", "").lower()
    if not function:
        raise TorznabError(200, "Missing parameter (t)")
    if function == "caps":
        return None
    if function not in _FUNCTIONS:
        raise TorznabError(202, "No such function")

    limit, offset = _number(params, "limit") or DEFAULT_LIMIT, _number(params, "offset") or 0
    text, imdb_id = params.get("q", "")[:300], params.get("imdbid", "").lower()
    if imdb_id:
        digits = imdb_id.removeprefix("tt")
        if not re.fullmatch(r"[0-9]{1,10}", digits):
            raise TorznabError(201, "Incorrect parameter (imdbid)")
        imdb_id = f"tt{digits.zfill(7)}"

    answerable = True
    season = episode = None
    if function == "tvsearch":
        try:
            season, episode = _number(params, "season"), _number(params, "ep")
        except TorznabError:
            # Daily shows are asked for by date (season=2024, ep=05/31): Dalia has no dates.
            answerable = False
    if not text and not imdb_id:
        narrowed = season is not None or episode is not None
        answerable = answerable and not narrowed and not any(params.get(k) for k in _OTHER_IDS)

    category = _FUNCTIONS[function][2]
    wanted = {int(c) // 1000 * 1000 for c in re.findall(r"[0-9]{1,9}", params.get("cat", ""))}
    if wanted:
        known = wanted & {MOVIES, TV}
        answerable = answerable and bool(known)
        if category is None and len(known) == 1:
            category = known.pop()
    return Query(
        text, imdb_id, season, episode, category, min(limit, MAX_LIMIT), offset, answerable
    )


def _number(params: Mapping[str, str], name: str) -> int | None:
    value = params.get(name)
    if not value:
        return None
    if not re.fullmatch(r"[0-9]{1,6}", value):
        raise TorznabError(201, f"Incorrect parameter ({name})")
    return int(value)


def capabilities(title: str) -> bytes:
    caps = ET.Element("caps")
    ET.SubElement(caps, "server", title=_clean(title))
    ET.SubElement(caps, "limits", default=str(DEFAULT_LIMIT), max=str(MAX_LIMIT))
    searching = ET.SubElement(caps, "searching")
    for name, supported, _category in _FUNCTIONS.values():
        ET.SubElement(searching, name, available="yes", supportedParams=supported)
    categories = ET.SubElement(caps, "categories")
    ET.SubElement(categories, "category", id=str(MOVIES), name="Movies")
    ET.SubElement(categories, "category", id=str(TV), name="TV")
    return _xml(caps)


def results(
    title: str,
    base_url: str,
    items: Iterable[tuple[Torrent, int]],
    published: datetime,
    offset: int,
    total: int,
) -> bytes:
    """A page of results: each release with its category."""
    rss = ET.Element("rss", version="2.0")
    channel = ET.SubElement(rss, "channel")
    ET.SubElement(
        channel,
        f"{{{_ATOM}}}link",
        href=f"{base_url}/torznab/api",
        rel="self",
        type="application/rss+xml",
    )
    _text(channel, "title", title)
    _text(channel, "description", "Italian releases from Dalia")
    _text(channel, "link", base_url)
    _text(channel, "language", "it")
    ET.SubElement(channel, f"{{{_TORZNAB}}}response", offset=str(offset), total=str(total))
    date = format_datetime(published)
    for torrent, category in items:
        _item(channel, torrent, category, date)
    return _xml(rss)


def _item(channel: ET.Element, torrent: Torrent, category: int, date: str) -> None:
    magnet = f"magnet:?xt=urn:btih:{torrent.infohash}&dn={quote(_clean(torrent.name), safe='')}"
    item = ET.SubElement(channel, "item")
    _text(item, "title", torrent.name)
    _text(item, "guid", torrent.infohash).set("isPermaLink", "false")
    _text(item, "pubDate", date)
    _text(item, "size", torrent.size)
    _text(item, "link", magnet)
    _text(item, "category", category)
    ET.SubElement(
        item, "enclosure", url=magnet, length=str(torrent.size), type="application/x-bittorrent"
    )
    languages = (_LANGUAGES[label] for label in parse_tags(torrent.name).languages)
    # No seeders: Dalia does not know them, and a made-up number would mislead.
    for name, value in (
        ("category", category),
        ("size", torrent.size),
        ("infohash", torrent.infohash),
        ("magneturl", magnet),
        ("imdb", torrent.imdb_id.removeprefix("tt")),
        ("imdbid", torrent.imdb_id),
        ("language", ", ".join(languages)),
    ):
        ET.SubElement(item, f"{{{_TORZNAB}}}attr", name=name, value=str(value))


def error(exc: TorznabError) -> bytes:
    return _xml(ET.Element("error", code=str(exc.code), description=str(exc)))


def _text(parent: ET.Element, tag: str, value: object) -> ET.Element:
    element = ET.SubElement(parent, tag)
    element.text = _clean(str(value))
    return element


def _clean(text: str) -> str:
    return _NOT_XML_RE.sub("", text)


def _xml(root: ET.Element) -> bytes:
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)
