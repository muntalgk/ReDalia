"""Playing without a debrid service: Stremio itself downloads the torrent from other people."""

from redalia.catalogue import Torrent
from redalia.episodes import is_collection

SERVICE = "p2p"
NAME = SHORT = "P2P"

# Dalia only has hashes: these, with the DHT, are where Stremio finds people to download from.
TRACKERS = (
    "udp://tracker.opentrackr.org:1337/announce",
    "udp://open.stealth.si:80/announce",
    "udp://tracker.torrent.eu.org:451/announce",
    "udp://open.demonii.com:1337/announce",
    "udp://explodie.org:6969/announce",
)


def is_playable(torrent: Torrent, series: bool) -> bool:
    """Whether the largest file is surely the wanted one.

    The files of a torrent are unknown without a debrid service, and Stremio opens the largest
    when it is not told which: in a pack, that would be any episode.
    """
    return not (torrent.is_pack if series else is_collection(torrent.name))


def source(infohash: str) -> dict:
    """The part of a Stremio stream that says where the video is."""
    return {
        "infoHash": infohash,
        "sources": [*(f"tracker:{url}" for url in TRACKERS), f"dht:{infohash}"],
    }
