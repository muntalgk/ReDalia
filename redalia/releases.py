"""Reading release names: quality, languages, group, title."""

import re
from dataclasses import dataclass, field

CAM = "CAM"
RESOLUTIONS = ("2160p", "1440p", "1080p", "720p", "576p", "480p")
OTHER_RESOLUTION = "other"

_SOURCES = (  # first match wins: Remux before BluRay, WEB-DL before WEBRip
    (r"remux", "BDRemux"),
    (r"blu-?ray|bdrip|brrip|bdmux", "BluRay"),
    (r"web-?dl|webmux|dlmux", "WEB-DL"),
    (r"web-?rip", "WEBRip"),
    (r"hdtv", "HDTV"),
    (r"dvd-?rip|dvdmux|dvd[59]?\b", "DVDRip"),
    (r"hd-?rip", "HDRip"),
    (r"sat-?rip", "SATRip"),
    (r"tv-?rip", "TVRip"),
)
_CODECS = (
    (r"x265|h\.?265|hevc", "HEVC"),
    (r"x264|h\.?264|\bavc\b", "AVC"),
    (r"\bav1\b", "AV1"),
    (r"xvid", "XviD"),
    (r"divx", "DivX"),
)
_AUDIO = (
    (r"atmos", "Atmos"),
    (r"true-?hd", "TrueHD"),
    (r"dts-?hd|dts[ .-]?ma\b", "DTS-HD"),
    (r"\bdts(?![ .-]?(?:hd|ma\b))", "DTS"),
    (r"\bddp|\bdd\+|e-?ac-?3", "DD+"),
    (r"(?<![e-])ac-?3|\bdd[ .]?[257]\b", "DD"),
    (r"\bflac", "FLAC"),
    (r"\baac", "AAC"),
    (r"\bmp3", "MP3"),
)
LANGUAGES = (  # label, flag, tokens, in display order
    ("ITA", "🇮🇹", {"ita", "italian"}),
    ("ENG", "🇬🇧", {"eng", "english"}),
    ("JAP", "🇯🇵", {"jap", "jpn", "japanese"}),
    ("SPA", "🇪🇸", {"spa", "esp", "spanish"}),
    ("FRA", "🇫🇷", {"fre", "fra", "french"}),
    ("GER", "🇩🇪", {"ger", "deu", "german"}),
    ("KOR", "🇰🇷", {"kor", "korean"}),
)
FLAGS = {label: flag for label, flag, _tokens in LANGUAGES}
_HDR = ("HDR10+", "HDR10", "HDR", "DV")

# Technical words that may end a name but are never a release group.
_NOT_GROUP = set(
    """dl rip mux dlmux webmux bdmux web webrip webdl ac3 eac3 dts aac ddp dd dd5 truehd atmos mp3
    flac opus sub subs subbed multisub multisubs multi x264 x265 h264 h265 hevc avc av1 10bit 8bit
    480p 576p 720p 1080p 2160p 4k uhd hdr hdr10 dv bluray bdrip brrip hdtv dvdrip remux proper
    repack xvid divx""".split()
).union(*(tokens for _label, _flag, tokens in LANGUAGES))
_GROUP_RE = re.compile(r"-\s*([A-Za-z0-9_.]{2,24})\s*(?:\[[^\]]*\])?$")
_EXTENSION_RE = re.compile(r"\.(mkv|mp4|avi|ts|m2ts)$", re.I)
_RESOLUTION_RE = re.compile(r"(2160|1440|1080|720|576|480)[pi]|\b(4k|uhd)\b", re.I)


# Filmed in a cinema or copied from its reel, said by the name. Not "Zodiac.TC" (Theatrical Cut),
# nor "Smog 1962 Telecine" (an old film, from its reel), nor the films called "Cam" and "Body Cam"
_CAM_RE = re.compile(
    r"(?<![a-z0-9])(?:h[dq][ .-]?cam(?:[ .-]?rip)?|cam[ .-]?rip|(?:h[dq])?[ .-]?tele[ .-]?sync"
    r"|h[dq][ .-]?t[sc](?:[ .-]?rip)?|ts[ .-]?rip|(?:md|ld|italian)[ .]t[sc]|ts-bg"
    r"|(?:md|ld)[ .]?cam|cpgcam|(?<=\])cam)(?![a-z0-9])",
    re.I,
)
_MAYBE_CAM_RE = re.compile(r"(?<![A-Za-z0-9])(?:T[SC]|(?i:tc[ .-]?rip|telecine))(?![A-Za-z0-9])")
# "2013.ITA.ENG.TC.1080p", 9.5 GB: a Theatrical Cut; a reel would come with cinema sound
_CUT_RE = re.compile(
    r"(?<![A-Za-z0-9])TC(?![A-Za-z0-9])(?=.*(?:1080|2160)p)"
    r"|(?:1080|2160)p.*(?<![A-Za-z0-9])TC(?![A-Za-z0-9])"
)
_DUBBED_RE = re.compile(r"(?<![a-z0-9])[ml]d(?![a-z0-9])", re.I)
_CAM_WORD_RE = re.compile(r"(?<![a-z0-9])cam(?![a-z0-9])", re.I)
_NOT_CAM_RE = re.compile(
    r"blu-?ray|(?:b[dr]|dvd|web)[ .-]?(?:rip|mux|dl)|remux|dvd[59]|dl-?mux|hdtv"
    r"|(?<![a-z])mux",
    re.I,
)
_CAM_YEAR_RE = re.compile(r"(?<!\d)(?:19|20)\d\d(?!\d)")


def is_cam(name: str) -> bool:
    base = re.sub(r"\.(?:mkv|mp4|avi|m2?ts)$", "", name or "", flags=re.I)
    if _CAM_RE.search(base):
        return True
    years = list(_CAM_YEAR_RE.finditer(base))
    good = _NOT_CAM_RE.search(base) or (_CUT_RE.search(base) and not _DUBBED_RE.search(base))
    if (
        _MAYBE_CAM_RE.search(base)
        and not good
        and (not years or max(y.group() for y in years) >= "1990")
    ):
        return True
    word = list(_CAM_WORD_RE.finditer(base))  # after the year it is no title
    return bool(word) and (word[-1].start() > years[-1].start() if years else not good)


@dataclass
class Tags:
    resolution: str = ""
    source: str = ""
    codec: str = ""
    group: str = ""
    hdr: list[str] = field(default_factory=list)
    audio: list[str] = field(default_factory=list)
    languages: list[str] = field(default_factory=list)


def parse_tags(name: str) -> Tags:
    base = _EXTENSION_RE.sub("", name or "")
    low = base.lower()
    tokens = set(re.split(r"[^a-z0-9+]+", low))
    tags = Tags(
        source=CAM
        if is_cam(name)
        else next((label for rx, label in _SOURCES if re.search(rx, low)), ""),
        codec=next((label for rx, label in _CODECS if re.search(rx, low)), ""),
        audio=[label for rx, label in _AUDIO if re.search(rx, low)],
        # Everything in Dalia is Italian, even when the name does not say it.
        languages=["ITA"] + [label for label, _f, toks in LANGUAGES[1:] if tokens & toks],
    )
    if m := _RESOLUTION_RE.search(base):
        tags.resolution = "2160p" if m.group(2) else f"{m.group(1)}p"
    if re.search(r"hdr10(\+|plus)", low):
        tags.hdr.append("HDR10+")
    elif "hdr10" in tokens:
        tags.hdr.append("HDR10")
    elif "hdr" in tokens:
        tags.hdr.append("HDR")
    if tokens & {"dv", "dovi"} or re.search(r"dolby.?vision", low):
        tags.hdr.append("DV")
    group = _GROUP_RE.search(base)
    if (
        group
        and not base.rstrip().endswith("...")  # cut by the site: the group is gone
        and not group.group(1).isdigit()
        and not set(re.split(r"[^a-z0-9]+", group.group(1).lower())) & _NOT_GROUP
    ):
        tags.group = group.group(1).strip(".")
    return tags


def merge_tags(torrent_name: str, file_name: str = "") -> Tags:
    """What the file name says, completed with what the torrent name says."""
    torrent, file = parse_tags(torrent_name), parse_tags(file_name.rsplit("/", 1)[-1])
    return Tags(
        resolution=file.resolution or torrent.resolution,
        source=CAM if CAM in (file.source, torrent.source) else file.source or torrent.source,
        codec=file.codec or torrent.codec,
        group=file.group or torrent.group,
        hdr=[h for h in _HDR if h in torrent.hdr or h in file.hdr],
        audio=file.audio or torrent.audio,
        languages=[k for k in FLAGS if k in torrent.languages or k in file.languages],
    )


def resolution_rank(resolution: str) -> int:
    return len(RESOLUTIONS) - RESOLUTIONS.index(resolution) if resolution in RESOLUTIONS else 0


_TITLE_END_RE = re.compile(
    r"[\s._(\[]+(?:(?:19|20)\d{2}\b|s\d{1,2}|stagion|season|complet|\d{3,4}[pi]\b|ita\b)|\s*[\[(]",
    re.I,
)


def guess_title(name: str) -> str:
    """The part of a release name before year, season or technical details."""
    end = _TITLE_END_RE.search(name, 1)
    title = name[: end.start()] if end else name
    return re.sub(r"[._\s]+", " ", title).strip(" -")
