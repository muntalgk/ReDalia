"""Finds the wanted movie or episode among the files of a torrent.

The rule everywhere: no file rather than the wrong one.
"""

import re
from dataclasses import dataclass

VIDEO_EXTENSIONS = tuple(
    ".mkv .mp4 .avi .wmv .mov .m4v .flv .ts .m2ts .webm .mpg .mpeg .vob .ogv .divx".split()
)
# "S01E06", "s01 e06", "S1xE06", "S01E01-16", "S01E01-E16", "S01E01 - E16". The separator leaves "."
# out, so "S02E03.1080p" is not a range up to 108; and after a spaced dash the "e" is needed,
# because "S01E02 - 46 Long" is a title. "S01E02-720p" and "S01E02-10bit" are not ranges.
_SXE_RE = re.compile(
    r"s(\d{1,2})\s*(?:x|[\W_]{0,3})\s*ep?(\d{1,3})"
    r"(?:(?:\s*[-–]{1,3}\s*ep?\.?\s*|[-–]{1,3})(\d{1,3})(?!\d|[pi](?![^\W_])|[ ._-]?bit))?",
    re.I,
)
_NXE_RE = re.compile(r"(?<!\d)(\d{1,2})x(\d{1,3})(?!\d)", re.I)
# The next episodes in the same file: "1x01-02", "S01E01E02". Not a date: "1x05-06.12.2011".
_NEXT_RE = re.compile(
    r"(?:[-–_+~,]|(?=e)| & )e?(\d{1,3})(?!\d|[pi](?![^\W_]))(?![.-]\d\d?[.-]\d)", re.I
)
MAX_JUMP = 5  # further than this, the second number is part of a title
_SEASONS_RE = re.compile(
    r"\b(?:s|seasons? |stagion[ei] |serie )(\d{1,2})(?:\s*-\s*s?(\d{1,2}))+\b(?!\s*e\d)", re.I
)


@dataclass(frozen=True)
class File:
    id: int
    name: str
    size: int = 0

    @property
    def is_video(self) -> bool:
        return self.name.lower().endswith(VIDEO_EXTENSIONS)


def _marks(name: str) -> list[tuple[int, int, int]]:
    marks = []
    for m in _SXE_RE.finditer(name):
        last = int(m[3]) if m[3] else _last(name, m.end(), m[2])
        marks.append((int(m[1]), int(m[2]), last))
    for m in _NXE_RE.finditer(name):
        season, episode = int(m[1]), int(m[2])
        if 1 <= season <= 40 and 0 <= episode <= 200:
            marks.append((season, episode, _last(name, m.end(), m[2])))
    return marks


def _last(name: str, position: int, first: str) -> int:
    """The last episode of a file, from what follows the first one in its name."""
    last = int(first)
    while (m := _NEXT_RE.match(name, position)) and len(m[1]) >= len(first):
        jump = int(m[1]) - last
        if jump != 1 and not (
            last == int(first) and name[position] == "-" and 1 < jump <= MAX_JUMP
        ):
            break
        last, position = int(m[1]), m.end()
    return last


def episode_marks(videos: list[File]) -> list[tuple[int, int, int, File]]:
    """``(season, first, last, file)`` for every mark in the names.

    A folder only speaks for a file that is alone in it: "Show S01E01-08/06.mkv" would
    otherwise make every file of the pack look like any episode.
    """
    marks, by_folder = [], {}
    for f in videos:
        folder, _slash, base = f.name.rpartition("/")
        own = _marks(base)
        marks += [(*mark, f) for mark in own]
        if not own:
            for mark in _marks(folder):
                if mark[1] == mark[2] or len(videos) == 1:
                    by_folder.setdefault(mark, []).append(f)
    return marks + [(*mark, files[0]) for mark, files in by_folder.items() if len(files) == 1]


def covers_season(name: str, season: int) -> bool:
    """False only when the name states a range of seasons that leaves this one out."""
    m = _SEASONS_RE.search(name)
    return not m or int(m[1]) <= season <= int(m[2])


# Ways to number the files of a pack without naming the season: "Ep 01 - Title",
# "01 - Title", "Show - 01 - Title" or "Show [01] Title".
_PLAIN_NUMBERS = (
    re.compile(r"\bep(?:isodio|isode)?[ .]*(\d{1,3})\b", re.I),
    re.compile(r"^[\[(]?(\d{1,3})\b"),
    re.compile(r"(?:-\s*|\[)(\d{2,3})(?=\s*(?:[-\[\](]|$))"),
)
_PART_RE = re.compile(r"\b(?:part[e]?|cour|vol(?:ume)?)[ ._]*\d", re.I)


@dataclass(frozen=True)
class Pack:
    """What is known about the numbering of a pack, besides the names of its files."""

    season: int
    first: int = 1
    last: int | None = None  # as stated by Dalia, or the length of the season
    length: int | None = None  # of the season
    # For a pack of the whole show, the numbers above count all the seasons together.
    whole_show: bool = False
    before: int = 0  # episodes in the previous seasons
    # For a single episode, the numbers in the name of the release, when Dalia has others.
    named: tuple[int, int] | None = None

    @property
    def is_single(self) -> bool:
        return self.first == self.last


def pack_of(
    name: str,
    season: int | None,
    episode: int | None,
    episode_end: int | None,
    wanted_season: int,
    seasons: dict[int, int],
) -> Pack | None:
    """What Dalia says of a release, for one season. ``seasons`` is how long each one is.

    None when the start is unknown: another season, or a part of one, that may start again
    from 1.
    """
    length = seasons.get(wanted_season)
    if season is None:
        lengths = {number: length for number, length in seasons.items() if number > 0}
        if wanted_season not in lengths or _PART_RE.search(name):
            return None
        before = sum(length for number, length in lengths.items() if number < wanted_season)
        total = sum(lengths.values())
        return Pack(wanted_season, 1, total, length, whole_show=True, before=before)
    if season != wanted_season:
        return None
    if episode is not None and episode_end in (None, episode):
        marks = {mark for mark in _marks(name) if mark[1] == mark[2]}
        named = marks.pop()[:2] if len(marks) == 1 else None
        return Pack(
            season,
            episode,
            episode,
            length,
            named=named if named != (season, episode) else None,
        )
    if _PART_RE.search(name):
        return None
    if episode is None:
        return Pack(season, 1, length, length)
    return Pack(season, episode, episode_end, length)


def _by_plain_number(videos: list[File], first: int) -> dict[int, File]:
    """Files by episode, only when their numbers are an unbroken sequence from ``first``.

    Anything else, such as numbering that goes on across seasons, is not trusted.
    """
    names = [_clean(f.name) for f in videos]
    for pattern in _PLAIN_NUMBERS:
        found = [(int(m[1]), f) for name, f in zip(names, videos, strict=True)
                 if (m := pattern.search(name)) and int(m[1])]  # fmt: skip
        numbers = sorted(number for number, _f in found)
        # a couple of extras without a number are fine: opening themes, a movie
        if len(found) < max(2, len(videos) - 3 if len(videos) > 6 else len(videos)):
            continue
        if numbers == list(range(first, first + len(numbers))):
            return dict(found)
    return {}


def _clean(path: str) -> str:
    """The file name without folder and extension, with plain single spaces."""
    base = path.rsplit("/", 1)[-1]
    return re.sub(r"[._\s]+", " ", base.rsplit(".", 1)[0])


# Season and episode in less usual forms, read on a cleaned name: "S01 - 01", "S02e 01",
# "1 x 01", "- 01-02 -", "Stagione 3 Puntata 1", "Stagione 2 - 10° episodio".
_LOOSE_MARKS = (
    re.compile(r"\bs(\d{1,2})[ -]{0,3}(?:e ?)?(\d{2,3})(?![\w])", re.I),
    re.compile(r"(?<!\d)(\d{1,2}) x (\d{1,3})(?!\w)", re.I),
    re.compile(r"- (\d{2})-(\d{2}) -"),
    re.compile(
        r"\b(?:stagione|season) (\d{1,2})[ -]*(?:puntata|ep(?:isodio|isode)?) ?(\d{1,3})\b", re.I
    ),
    re.compile(r"\b(?:stagione|season) (\d{1,2})[ -]+(\d{1,3})° ?ep", re.I),
)  # fmt: skip
_EXTRA_RE = re.compile(
    r"\b(?:sigl[ae]|opening|ending|intro|extras?|trailer|spot|menu|anteprima|eyecatch"
    r"|anticipazion[ei]|credits|music video|sample|schede|cd ?\d|nc(?:op|ed) ?\d*"
    r"|preview|bonus|dopofestival)\b",
    re.I,
)
_NUMBER_RE = re.compile(r"(?<!\d)\d{1,4}(?!\w)")


def _loose_marks(videos: list[File]) -> list[tuple[int, int, File]]:
    """``(season, episode, file)``, only when one form fits nearly all files."""
    names = [_clean(f.name) for f in videos]
    for pattern in _LOOSE_MARKS:
        found = [(int(m[1]), int(m[2]), f) for name, f in zip(names, videos, strict=True)
                 if (m := pattern.search(name))]  # fmt: skip
        distinct = {(season, episode) for season, episode, _f in found}
        if len(found) >= max(2, len(videos) * 0.9) and len(distinct) >= len(found) * 0.8:
            return found
    return []


def _shift(numbers: list[int], pack: Pack) -> int | None:
    """What to add to an episode to get its number in the files. None when unsure.

    Numbering that goes on across seasons ("317" to "368") is followed only when there are
    exactly as many files as episodes: otherwise the two count in different ways.
    """
    if len(numbers) < 2 or pack.last is None:
        return None
    unbroken = numbers == list(range(numbers[0], numbers[0] + len(numbers)))
    expected = pack.last - pack.first + 1
    if unbroken and numbers[0] > pack.first and len(numbers) == expected:
        return numbers[0] - pack.first
    inside = [n for n in numbers if pack.first <= n <= pack.last]
    # A file may be missing, but the last number must be the right one: with one episode
    # more or less the two count in different ways. Themes are often numbered 99.
    if (
        len(inside) >= max(2, expected * 0.9)
        and pack.last in numbers
        and pack.last + 1 not in numbers
    ):
        return 0
    return None


def _by_marks(marks: list[tuple[int, int, File]], pack: Pack, episode: int) -> File | None:
    """For files that state a season, when it is not numbered the way Dalia does."""
    seasons = {season for season, _e, _f in marks}
    if pack.last is None or pack.whole_show:
        return None
    inside = pack.first <= episode <= pack.last
    if inside and pack.first > 1 and pack.season not in seasons:
        # the same episodes, divided in more seasons
        in_order = {(season, number): f for season, number, f in sorted(marks, key=lambda m: m[:2])}
        whole = all((s, n - 1) in in_order for s, n in in_order if n > 1)
        if whole and len(in_order) == len(marks) == pack.last - pack.first + 1:
            return list(in_order.values())[episode - pack.first]
    if len(seasons) != 1:
        return None
    by_number = {number: f for _s, number, f in marks}
    if len(by_number) != len(marks):
        return None
    if seasons != {pack.season} and all(pack.first <= n <= pack.last for n in by_number):
        return by_number.get(episode)  # another name for the same season: trust Dalia
    # overlapping numbers would give the same file to two episodes
    if min(by_number) <= pack.last:
        return None
    shift = _shift(sorted(by_number), pack)
    return by_number.get(episode + shift) if shift else None


def _by_position(videos: list[File], pack: Pack, episode: int) -> File | None:
    """For files that state no season: the number found at the same place in all the names."""
    groups: dict[str, dict[int, list[File]]] = {}
    episodes = [f for f in videos if not _EXTRA_RE.search(_clean(f.name))]
    for f in episodes:
        name = _clean(f.name).lower()
        for m in _NUMBER_RE.finditer(name):
            number = int(m[0])
            double = re.match(r"-(\d{1,3})(?!\w)", name[m.end() :])  # "01-02 - Title"
            group = groups.setdefault(name[: m.start()], {})
            if number:
                group.setdefault(number, []).append(f)
            if double and int(double[1]) == number + 1:
                group.setdefault(number + 1, []).append(f)

    for group in sorted(groups.values(), key=len, reverse=True):
        shift = _shift(sorted(group), pack)
        if shift is None or (shift and len(group) < len(episodes) / 2):
            continue
        found = group.get(episode + shift, [])
        # two versions side by side are fine, two halves are not, two folders may be two seasons
        if len({f.name.rpartition("/")[0] for f in found}) != 1:
            return None
        if len(found) > 1 and any(_HALF_RE.search(_clean(f.name)) for f in found):
            return None
        return max(found, key=lambda f: f.size)

    # "Show Ep 01…12" and "Show2 Ep 01…12" for episodes 1 to 24
    halves = [g for g in groups.items() if len(g[1]) > 1 and len(g[1]) * 2 == len(episodes)]
    if len(halves) == 2 and pack.last == len(episodes) and pack.first == 1:
        (name, one), (other, two) = sorted(halves, key=lambda g: len(g[0]))
        half = len(one)
        unbroken = sorted(one) == sorted(two) == list(range(1, half + 1))
        head = name.split(" ", 1)
        if unbroken and other == f"{head[0]}2 {head[-1]}":
            return (one if episode <= half else two)[(episode - 1) % half + 1][0]
    return None


_ORDINALS = {"prima": "1", "seconda": "2", "terza": "3", "quarta": "4", "quinta": "5", "sesta": "6"}
_ORDINAL_RE = re.compile(rf"\b({'|'.join(_ORDINALS)}) (?=parte|puntata)")
_SPAN_RE = re.compile(r"(?<!\d)(\d{1,3}) ?- ?(\d{1,3})(?!\d)")


def _held(name: str, turn: int | None) -> range:
    """The episodes of a file, from the number at that turn in its name or, without a turn, from
    a range."""
    if turn is None:
        m = _SPAN_RE.search(name)
        return range(int(m[1]), int(m[2]) + 1) if m else range(0)
    numbers = list(re.finditer(r"\d+", name))[turn:]
    if not numbers or len(numbers[0][0]) > 4:
        return range(0)
    first = last = int(numbers[0][0])
    for number in re.findall(r"\b(?:ep)?(\d+)\b", name[numbers[0].end() :]):
        if len(number) == len(numbers[0][0]) and int(number) == last + 1:
            last += 1
    return range(first, last + 1)


def _by_turn(
    videos: list[File], pack: Pack, episode: int, marks: list[tuple[int, int, File]] | None = None
) -> File | None:
    """For names with nothing in common: only when their numbers give every episode exactly once,
    and no other way to read them gives another file."""
    if pack.last is None or not pack.first <= episode <= pack.last:
        return None
    if marks and (pack.whole_show or {season for season, _n, _f in marks} != {pack.season}):
        return None
    marked = {f for _s, _n, f in marks or []}
    expected = pack.last - pack.first + 1
    names = [
        _ORDINAL_RE.sub(lambda m: _ORDINALS[m[1]] + " ", _clean(f.name).lower()) for f in videos
    ]
    chosen = set()
    for turn in (0, 1, 2, None):
        held = [(number, f) for _s, number, f in marks or []]
        for name, f in zip(names, videos, strict=True):
            if f not in marked:
                held += [(number, f) for number in _held(name, turn)]
        if len({f for _n, f in held}) < (len(videos) - 3 if len(videos) > 6 else len(videos)):
            continue
        numbers = sorted(number for number, _f in held if number)
        if len(numbers) != expected or numbers != list(range(numbers[0], numbers[0] + expected)):
            continue
        if numbers[0] == pack.first or (not marks and (numbers[0] > pack.first or numbers[0] == 1)):
            chosen.add(dict(held)[episode - pack.first + numbers[0]])
    return chosen.pop() if len(chosen) == 1 else None


_FOLDER_SEASON_RE = re.compile(r"\b(?:stagione|season|serie|s) ?(\d{1,2})\b(?! ?-)", re.I)


def _season_folder(videos: list[File], season: int) -> list[File]:
    """The files of a season, for packs with one folder for each."""
    folders: dict[str, set[int]] = {}
    for f in videos:
        parent = f.name.rpartition("/")[0]
        name = re.sub(r"[._\s]+", " ", parent.rpartition("/")[2])
        folders[parent] = {int(n) for n in _FOLDER_SEASON_RE.findall(name)}
    if len({n for numbers in folders.values() for n in numbers}) < 2:
        return []
    return [f for f in videos if folders[f.name.rpartition("/")[0]] == {season}]


_YEAR_RE = re.compile(r"\b(?:19|20)\d{2}\b(?!-\d\d-)")
_PIECE_RE = re.compile(
    r"\bcd ?\d|\b(?:part[ei]?|dis[ck]|chapter|capitolo) ?(?:\d|i{1,3}\b)"
    r"|\b(?:i{1,3}|\d°?|prim[ao]|second[ao]) (?:parte|tempo|puntata)\b",
    re.I,
)
# An episode cut in two: "01 1p", "01_a"
_HALF_RE = re.compile(rf"{_PIECE_RE.pattern}|\b(?:\dp|p\d|\da parte|\d+ [ab]{{1,2}})\b", re.I)
_COLLECTION_RE = re.compile(
    r"saga|(?:tri|quadri|penta|esa|tetra|duo?)log|colle[ct]t?ion|collezione|cofanetto|antolog"
    r"|filmograf|\bfilms\b|\b1 ?[-,&+] ?[2-9]\b|\b(?:19|20)\d{2} ?- ?(?:19|20)\d{2}\b",
    re.I,
)


def is_collection(release: str) -> bool:
    """Whether the name of a release announces more than one film."""
    return bool(_COLLECTION_RE.search(re.sub(r"[._]", " ", release)))


def _is_dated(file: File, year: str, right: bool) -> bool:
    """Whether the name has a year, and it is the right one or not, give or take one."""
    years = [int(y) for y in _YEAR_RE.findall(_clean(file.name))]
    if not years or not year.isdigit():
        return False
    return any(abs(int(year) - y) <= 1 for y in years) == right


def pick_movie(files: list[File], release: str = "", year: str = "") -> File | None:
    """The film, or None when it is in pieces or cannot be told from the others with it."""
    videos = [f for f in files if f.is_video]
    if not videos:
        return None
    largest = max(videos, key=lambda f: f.size)
    films = [f for f in videos if f.size >= largest.size / 4]
    if len(films) == 1:
        others = [f for f in videos if f is not largest and not _EXTRA_RE.search(_clean(f.name))]
        if not others or not _is_dated(largest, year, right=False):
            return largest
        # the largest is a film of another year: is the wanted one next to it?
        films = [f for f in others if _is_dated(f, year, right=True)]
        if not films:
            return None if is_collection(release) else largest
    for f in films:
        if f.name.rpartition("/")[2] == release:
            return f

    dated = [(f, [int(y) for y in _YEAR_RE.findall(_clean(f.name))]) for f in films]
    if year.isdigit() and any(years for _f, years in dated):
        # Italian releases often carry the year of the Italian premiere
        away = {f: min((abs(int(year) - y) for y in years), default=99) for f, years in dated}
        nearest = min(away.values())
        if nearest <= 1:
            films = [f for f in films if away[f] == nearest]
        elif all(years for _f, years in dated):
            return None
    if len(films) == 1:
        return films[0]

    if all(f.name.lower().endswith(".m2ts") for f in films):
        return max(films, key=lambda f: f.size)  # a Blu-ray folder
    # "Film CD1" and "Film CD2", "VTS_01_1" and "VTS_01_2", "Film 1" and "Film 2"
    shapes = [re.sub(r"\d+", "#", _clean(f.name).lower()) for f in films]
    if len(set(shapes)) < len(shapes) and len({_clean(f.name) for f in films}) > 1:
        return None
    if sum(bool(_PIECE_RE.search(_clean(f.name))) for f in films) > 1 or len(films) > 4:
        return None
    if is_collection(release):
        return None
    return max(films, key=lambda f: f.size)


def pick_file(
    files: list[File],
    season: int,
    episode: int,
    special: bool = False,
    pack: Pack | None = None,
) -> File | None:
    """The file to play, or None when no file is surely the one asked for.

    ``special`` relaxes the check for a torrent with a single file: specials often carry
    their own title or a different number. ``pack`` comes from :func:`pack_of`.
    """
    videos = [f for f in files if f.is_video]
    if not videos:
        return None
    largest = max(videos, key=lambda f: f.size)
    marks = episode_marks(videos)
    found = [
        (b - a if a < episode else 0, f)
        for s, a, b, f in marks
        if s == season and a <= episode <= b
    ]
    if found:  # the most precise one
        return min(found, key=lambda item: item[0])[1]
    if len(videos) == 1:
        # Dalia placed this very episode, and knows shows whose seasons have two numberings
        placed = pack and not pack.whole_show
        if marks:
            renamed = placed and pack.named == marks[0][:2]
            placed = placed and pack.is_single and (marks[0][0] != season or renamed)
        return largest if special or placed else None
    if pack is None:
        return _by_loose_marks(videos, None, season, episode)
    if pack.is_single:
        episodes = [f for f in videos if not _EXTRA_RE.search(_clean(f.name))]
        return pick_file(episodes, season, episode, pack=pack) if len(episodes) == 1 else None
    if marks:
        each = [(s, number, f) for s, a, b, f in marks for number in range(a, b + 1)]
        if found := _by_marks([mark for mark in each if mark[1]], pack, episode):
            return found
        strays = {f for _s, _a, _b, f in marks}
        if any(s == season for s, _a, _b, _f in marks):
            unmarked = [f for f in videos if f not in strays]
            return _by_loose_marks(unmarked, None, season, episode) or _by_turn(
                videos, pack, episode, each
            )
        if pack.whole_show or len(strays) > 2:
            return None
        return pick_file([f for f in videos if f not in strays], season, episode, pack=pack)

    if inside := _season_folder(videos, season):
        return pick_file(inside, season, episode, pack=Pack(season, 1, pack.length, pack.length))
    number = episode + pack.before
    episodes = [f for f in videos if not _EXTRA_RE.search(_clean(f.name))]
    plain = _by_plain_number(videos, pack.first) or _by_plain_number(episodes, pack.first)
    if number in plain and (not pack.whole_show or max(plain) == pack.last):
        return plain[number]
    if _loose_marks(videos):
        return _by_loose_marks(videos, pack, season, episode)
    found = _by_position(videos, pack, number)
    return found if found or plain else _by_turn(episodes, pack, number)


def _by_loose_marks(
    videos: list[File], pack: Pack | None, season: int | None, episode: int
) -> File | None:
    marks = _loose_marks(videos)
    if found := [f for s, number, f in marks if (s, number) == (season, episode)]:
        if len(found) > 1:
            found = [f for f in found if not _EXTRA_RE.search(_clean(f.name))]
        return found[0] if len(found) == 1 else None
    return _by_marks(marks, pack, episode) if pack else None
