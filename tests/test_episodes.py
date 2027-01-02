import pytest

from redalia.episodes import (
    File,
    Pack,
    covers_season,
    episode_marks,
    pack_of,
    pick_file,
    pick_movie,
)


@pytest.mark.parametrize(
    ("name", "marks"),
    [
        ("Show.S01E06.1080p.mkv", [(1, 6, 6)]),
        ("Show S01e01-16", [(1, 1, 16)]),
        ("Show 1x06.mkv", [(1, 6, 6)]),
        ("Show.x264.1920x1080.mkv", []),
        ("Show S01E01-08/Show.S01E06.mkv", [(1, 6, 6)]),
        ("Show S01E06/video.mkv", [(1, 6, 6)]),
        ("Show S01E02 - 46 Long.mkv", [(1, 2, 2)]),  # a title, not a range
        ("Show S01E02 - E04.mkv", [(1, 2, 4)]),
        ("Show.1x01-02.ITA.mkv", [(1, 1, 2)]),
        ("Show 1x01_02 Title.avi", [(1, 1, 2)]),
        ("Show 1x01+02 Title.avi", [(1, 1, 2)]),
        ("Show 1x21 & 22 - Title.avi", [(1, 21, 22)]),
        ("Show 1x01e02.avi", [(1, 1, 2)]),
        ("Show.S01E01E02.mkv", [(1, 1, 2)]),
        ("Show S1xE11-E12.mkv", [(1, 11, 12)]),
        ("Show - 2x05-06-07 - Title.avi", [(2, 5, 7)]),
        ("Show.5x09-12.avi", [(5, 9, 12)]),
        ("Show 7x00 - Special.avi", [(7, 0, 0)]),
        ("Show 6x01-720p.mkv", [(6, 1, 1)]),
        ("Show 1x01-10bit.mkv", [(1, 1, 1)]),
        ("Show 1x01-1080p.mkv", [(1, 1, 1)]),
        ("Show.1x07.1080p.mkv", [(1, 7, 7)]),
        ("Show 1x14-1998.avi", [(1, 14, 14)]),
        ("Show 1x05-06.12.2011.avi", [(1, 5, 5)]),
        ("Show 1x01-13 title.avi", [(1, 1, 1)]),
        ("Show 1x04 - 5.000 dollars.avi", [(1, 4, 4)]),
        ("Show 1x04 - 05 - Title.avi", [(1, 4, 4)]),
        ("Show 9x14-200.avi", [(9, 14, 14)]),
        ("Show 5x06 (94).avi", [(5, 6, 6)]),
        ("Show 1x08-07.avi", [(1, 8, 8)]),
        ("Show 1x01-2.avi", [(1, 1, 1)]),
    ],
)
def test_episode_marks(name, marks):
    assert [mark[:3] for mark in episode_marks([File(1, name)])] == marks


def test_pack_of():
    seasons = {0: 9, 1: 10, 2: 24, 5: 16}
    assert pack_of("Show S05 Complete", 5, None, None, 5, seasons) == Pack(5, 1, 16, 16)
    assert pack_of("Show S02e19-21", 2, 19, 21, 2, seasons) == Pack(2, 19, 21, 24)
    assert pack_of("Show S02E03 Parte 2", 2, 3, None, 2, seasons) == Pack(2, 3, 3, 24)
    assert pack_of("Show S02", 2, None, None, 5, seasons) is None
    assert pack_of("Show S02 Parte2", 2, None, None, 2, seasons) is None
    whole = Pack(5, 1, 50, 16, whole_show=True, before=34)
    assert pack_of("Show S01-S05", None, None, None, 5, seasons) == whole
    assert pack_of("Show S01-S05", None, None, None, 7, seasons) is None


def test_covers_season():
    assert covers_season("Show S01-S04 ITA", 3)
    assert covers_season("Show Serie Completa", 9)
    assert not covers_season("Show S01-04 ITA", 5)


@pytest.mark.parametrize(
    "name",
    ["Show - Season 01-04", "Show - Stagioni 1-4", "Show Serie 1-4", "Show S01-S02-S03-S04",
     "Show - Stagioni 1-2-3-4"],
)  # fmt: skip
def test_ranges_of_seasons(name):
    assert [covers_season(name, season) for season in (1, 3, 4, 5)] == [True, True, True, False]


@pytest.mark.parametrize("name", ["Show Stagione 1 - 2011", "Show S01-02e01-28", "Show Season 1"])
def test_names_without_a_range_of_seasons(name):
    assert covers_season(name, 9)


class TestPickFile:
    pack = [File(i, f"Pack S01E01-03/Show.S01E0{i}.mkv", i) for i in (1, 2, 3)]

    def test_episode_in_a_pack(self):
        assert pick_file(self.pack, 1, 2).id == 2

    def test_never_another_episode(self):
        assert pick_file(self.pack, 1, 4) is None
        assert pick_file(self.pack[:1], 1, 2) is None

    def test_single_file_without_a_number(self):
        assert pick_file([File(7, "video.mkv")], 1, 2, pack=Pack(1, 2, 2)).id == 7
        assert pick_file([File(7, "video.mkv")], 1, 2) is None

    def test_special_with_another_number(self):
        assert pick_file([File(7, "Show.S00E05.mkv")], 4, 0) is None
        assert pick_file([File(7, "Show.S00E05.mkv")], 4, 0, special=True).id == 7

    def test_an_episode_placed_by_dalia_under_another_season(self):
        file = File(7, "Show.S17E42.mkv")
        assert pick_file([file], 4, 2, pack=Pack(4, 2, 2)).id == 7
        assert pick_file([file], 4, 2) is None
        assert pick_file([File(7, "Show.S04E03.mkv")], 4, 2, pack=Pack(4, 2, 2)) is None

    def test_a_whole_show(self):
        def whole(season, before):
            return Pack(season, 1, 6, 3, whole_show=True, before=before)

        in_a_row = [File(i, f"Show - 00{i} - T.mkv") for i in range(1, 7)]
        assert pick_file(in_a_row, 2, 1, pack=whole(2, 3)).id == 4
        assert pick_file(in_a_row[:5], 2, 1, pack=whole(2, 3)) is None
        folders = [
            File(s * 10 + e, f"Show/Stagione {s}/0{e} T.mkv") for s in (1, 2) for e in (1, 2, 3)
        ]
        assert pick_file(folders, 2, 3, pack=whole(2, 3)).id == 23
        flat = [File(i, f"0{e} T{s}.mkv") for i, (s, e) in enumerate(((1, 1), (2, 1), (1, 2)))]
        assert pick_file(flat, 1, 1, pack=whole(1, 0)) is None
        film = [File(1, "Something else.mkv")]
        assert pick_file(film, 1, 1, pack=whole(1, 0)) is None

    @pytest.mark.parametrize(
        ("names", "first", "expected"),
        [
            (["Ep 01 - A.mkv", "Ep 02 - B.mkv", "Ep 03 - C.mkv"], 1, 1),
            (["01.mp4", "02.mp4", "03.mp4"], 1, 1),
            (["Scrubs.-.II^.serie.-.01.-.A.avi", "Scrubs.-.II^.serie.-.02.-.B.avi"], 1, 1),
            (["Bebop [01] A.mp4", "Bebop [02] B.mp4"], 1, 1),
            (["Show S2 - 01 [1080p].mkv", "Show S2 - 02 [1080p].mkv"], 1, 1),
            (["Ep. 19 - A.mkv", "Ep. 20 - B.mkv"], 19, None),  # episode 2 is not in it
            (["579 A.mkv", "580 B.mkv"], 1, None),  # numbered across seasons
            (["01 A.mkv", "03 C.mkv"], 1, None),  # one is missing: which numbering is it?
            (["01 A.mkv", "02 B.mkv"], None, None),  # several seasons or a part of one
            (["01 A.mkv", "S02E01.mkv", "S02E03.mkv"], 1, None),
        ],
    )
    def test_plain_numbers(self, names, first, expected):
        pack = Pack(2, first) if first else None
        chosen = pick_file([File(i, n) for i, n in enumerate(names)], 2, 2, pack=pack)
        assert (chosen.id if chosen else None) == expected

    def test_a_folder_does_not_speak_for_a_whole_pack(self):
        files = [File(i, f"Show S01E01-03/{i:02} - Title.mkv") for i in (1, 2, 3)]
        assert pick_file(files, 1, 3) is None
        assert pick_file(files, 1, 3, pack=Pack(1, 1, 3)).id == 3
        apart = [File(i, f"Show/S01E0{i}/video.mkv") for i in (1, 2, 3)]
        assert pick_file(apart, 1, 3).id == 3
        extra = [File(1, "Show S01E01-03/Show S01E01.mkv"), File(2, "Show S01E01-03/Other.mkv")]
        assert pick_file(extra, 1, 3) is None

    @pytest.mark.parametrize(
        ("name", "last"),
        [
            ("Show - S02 - {:02} - Title.mkv", 3),
            ("Show.s02.{:02}.720p.mkv", 3),
            ("Show.S02e.{:02}.Ita.mkv", 3),
            ("SHOW_-_2_x_{:02}_-_Title.avi", 3),
            ("Show - 02-{:02} - Title.mkv", 3),
            ("Show.Stagione 2.Puntata.{}.mkv", 3),
            ("Show - Stagione 2 - {}° episodio.avi", 3),
            ("Show {:02} - Title.mkv", 3),
            ("Show.2004.E{:02}.1080p.mkv", 3),
            ("Show - 20{:02} - Title.avi", 3),  # season and episode in one number
            ("Show {:03} Title.mkv", 3),
            ("Show S05E{:02}.mkv", 3),  # Dalia numbers the season in another way
        ],
    )
    def test_ways_to_number(self, name, last):
        files = [File(i, name.format(i)) for i in range(1, last + 1)]
        for episode in range(1, last + 1):
            assert pick_file(files, 2, episode, pack=Pack(2, 1, last)).id == episode
        assert pick_file(files, 2, last + 1, pack=Pack(2, 1, last)) is None

    def test_numbering_across_seasons(self):
        files = [File(i, f"0{i} - Title.mkv") for i in range(317, 327)]
        assert pick_file(files, 7, 1, pack=Pack(7, 1, 10)).id == 317
        assert pick_file(files, 7, 10, pack=Pack(7, 1, 10)).id == 326
        # one episode more or less: the two do not count in the same way
        assert pick_file(files, 7, 1, pack=Pack(7, 1, 9)) is None
        assert pick_file(files, 7, 1, pack=Pack(7, 1, 11)) is None
        assert pick_file(files, 7, 1, pack=Pack(7, 1)) is None
        marked = [File(i, f"Show S02E{i}.mkv") for i in range(25, 28)]
        assert pick_file(marked, 2, 1, pack=Pack(2, 1, 3)).id == 25

    def test_overlapping_numbers_are_not_shifted(self):
        files = [File(i, f"Show S01E0{i}.mkv") for i in range(2, 6)]
        assert pick_file(files, 1, 1, pack=Pack(1, 1, 4)) is None

    def test_other_seasons_are_never_taken(self):
        files = [File(s * 10 + e, f"Show - S0{s} - 0{e} - T.mkv") for s in (5, 6) for e in (1, 2)]
        assert pick_file(files, 5, 2, pack=Pack(5, 1, 2)).id == 52
        assert pick_file(files, 4, 2, pack=Pack(4, 1, 2)) is None

    def test_extras_and_double_episodes(self):
        names = ["00_Sigla iniziale", "01-02 - A", "03 - B", "04 - C", "05_Sigla finale", "99"]
        files = [File(i, f"{name}.mkv") for i, name in enumerate(names)]
        pack = Pack(1, 1, 4)
        assert [pick_file(files, 1, e, pack=pack).id for e in (1, 2, 3, 4)] == [1, 1, 2, 3]
        assert pick_file(files, 1, 5, pack=pack) is None

    def test_two_halves(self):
        files = [
            File(half * 10 + e, f"P{half}/Show{'2' if half == 2 else ''}_Ep_0{e}.mp4")
            for half in (2, 1)
            for e in (1, 2, 3)
        ]
        picked = [pick_file(files, 3, e, pack=Pack(3, 1, 6)).id for e in range(1, 7)]
        assert picked == [11, 12, 13, 21, 22, 23]

    def test_a_film_in_two_discs_is_not_two_episodes(self):
        files = [File(i, f"Film.2006.CD{i}.avi") for i in (1, 2)]
        assert pick_file(files, 1, 1, pack=Pack(1, 1, 2)) is None

    def test_a_file_that_begins_with_the_episode(self):
        files = [
            File(1, "Show 1x01-02.mkv"),
            File(2, "Spin-off 1x01.mkv"),
            File(3, "Show 1x03.mkv"),
        ]
        assert [pick_file(files, 1, e).id for e in (1, 2, 3)] == [1, 1, 3]
        both = [File(1, "Show 1x01-02.mkv"), File(2, "Show 1x02.mkv")]
        assert pick_file(both, 1, 2).id == 2

    def test_a_single_episode_named_in_another_way(self):
        pack = pack_of("Show S05E07 ITA", 5, 9, None, 5, {5: 12})
        assert pack.named == (5, 7)
        assert pick_file([File(1, "Show.5x07.mkv")], 5, 9, pack=pack).id == 1
        assert pick_file([File(1, "Show.5x08.mkv")], 5, 9, pack=pack) is None

    def test_a_single_episode_with_extras(self):
        pack = Pack(1, 2, 2)
        files = [File(1, "Title.mkv"), File(2, "Trailer.mkv"), File(3, "Show - Preview.mkv")]
        assert pick_file(files, 1, 2, pack=pack).id == 1
        assert pick_file([*files, File(4, "Other.mkv")], 1, 2, pack=pack) is None

    def test_seasons_cut_in_another_way(self):
        files = [File(s * 10 + e, f"Show S0{s}E0{e}.mkv") for s in (2, 3) for e in (1, 2, 3)]
        picked = [pick_file(files, 1, e, pack=Pack(1, 14, 19)).id for e in range(14, 20)]
        assert picked == [21, 22, 23, 31, 32, 33]
        assert pick_file(files, 1, 20, pack=Pack(1, 14, 19)) is None
        assert pick_file(files, 1, 14, pack=Pack(1, 14, 20)) is None
        assert pick_file(files[1:], 1, 14, pack=Pack(1, 14, 18)) is None

    def test_a_stray_episode(self):
        files = [File(i, f"0{i} - Title.mkv") for i in range(1, 5)]
        stray = File(9, "Show 2x07 - Title.mkv")
        assert pick_file([*files, stray], 1, 3, pack=Pack(1, 1, 4)).id == 3
        assert pick_file([*files, stray], 1, 5, pack=Pack(1, 1, 5)) is None

    def test_only_some_files_state_the_season(self):
        names = ["Show 2x01.mkv", "02) A.mkv", "03) 500 B.mkv", "Show S02E04.mkv"]
        files = [File(i, name) for i, name in enumerate(names, 1)]
        picked = [pick_file(files, 2, e, pack=Pack(2, 1, 4)).id for e in (1, 2, 3, 4)]
        assert picked == [1, 2, 3, 4]
        assert pick_file(files[:3], 2, 2, pack=Pack(2, 1, 4)) is None  # one is missing
        special = [File(1, "Show 2x00.mkv"), *files[1:3]]
        assert pick_file(special, 2, 1, pack=Pack(2, 1, 3)) is None
        words = [File(1, "Show.8x01.A.mkv")]
        words += [File(i, f"Show.Stagione.8.Ep.0{i}.T.mkv") for i in (2, 3)]
        assert pick_file(words, 8, 3, pack=Pack(8, 1, 9)).id == 3

    @pytest.mark.parametrize(
        ("names", "expected"),
        [
            (["Show 01 A", "02 - B", "Ep_03_C", "4 D"], [0, 1, 2, 3]),
            (["Vol 1 (1-3)", "Vol 2 (4-6)"], [0, 0, 0, 1, 1, 1]),
            (["01 - A - 02 - B", "03 - C - 04 - D", "05 - E"], [0, 0, 1, 1, 2]),
            (["Title - prima parte", "Other - seconda parte"], [0, 1]),
            (["A 2001 - 1di2", "B - 2di2 - 1999"], [0, 1]),
        ],
    )
    def test_names_with_nothing_in_common(self, names, expected):
        files = [File(i, f"{name}.mkv") for i, name in enumerate(names)]
        pack = Pack(1, 1, len(expected))
        episodes = range(1, len(expected) + 1)
        assert [
            getattr(pick_file(files, 1, e, pack=pack), "id", None) for e in episodes
        ] == expected

    @pytest.mark.parametrize(
        "names",
        [
            ["Show 01 A", "02 - B", "Ep_04_C"],  # one is missing
            ["Show 01 A", "02 - B", "Ep_02_C"],  # one is twice
            ["A 1 of 2001", "3 of 2000", "2 - 2002"],  # two ways to read them
            ["Part 1 AC3", "B Part 2 AC3"],
        ],
    )
    def test_numbers_that_leave_a_doubt(self, names):
        files = [File(i, f"{name}.mkv") for i, name in enumerate(names)]
        assert [pick_file(files, 1, e, pack=Pack(1, 1, 3)) for e in (1, 2, 3)] == [None] * 3

    @pytest.mark.parametrize("halves", ["(1p) (2p)", "p1 p2", "1p 2p", "Parte.1 Parte.2"])
    def test_an_episode_in_two_halves(self, halves):
        files = [File(1, "02 - B.mkv"), File(2, "03 - C.mkv")]
        files += [File(i, f"01 - A {half}.mkv", i) for i, half in enumerate(halves.split(), 3)]
        assert pick_file(files, 1, 1, pack=Pack(1, 1, 3)) is None
        assert pick_file(files, 1, 2, pack=Pack(1, 1, 3)).id == 1
        versions = [*files[:2], File(3, "01 - A.mkv", 3), File(4, "01 - A v2.mkv", 4)]
        assert pick_file(versions, 1, 1, pack=Pack(1, 1, 3)).id == 4

    def test_extras_numbered_like_the_episodes(self):
        files = [File(i, f"Show - 02-0{i} - Title.mkv") for i in (1, 2, 3)]
        files.append(File(9, "Show - Extra - 02-01 - Interview.mkv", 99))
        assert pick_file(files, 2, 1, pack=Pack(2, 1, 3)).id == 1

    def test_no_video(self):
        assert pick_file([File(1, "readme.txt", 5)], 1, 1) is None


class TestPickMovie:
    @staticmethod
    def pick(names, release="Film", year="1990", sizes=None):
        files = [File(i, n, (sizes or [100] * 9)[i]) for i, n in enumerate(names)]
        chosen = pick_movie(files, release, year)
        return chosen.name if chosen else None

    def test_the_largest_video(self):
        files = [File(1, "sample.mkv", 5), File(2, "film.mkv", 50), File(3, "extra.iso", 900)]
        assert pick_movie(files).id == 2
        assert pick_movie([File(3, "disc.iso", 900)]) is None

    def test_the_right_film_of_a_collection(self):
        names = ["Film (1984) 1080p.mkv", "Film 2 (1990) 1080p.mkv"]
        assert self.pick(names, "Film 1-2 SAGA", "1984", [90, 100]) == names[0]
        assert self.pick(names, "Film 1-2 SAGA", "1991") == names[1]  # Italian premiere
        assert self.pick(names, "Film 1-2 SAGA", "2003") is None
        assert self.pick(names, "Film 1-2 SAGA", "") is None

    def test_the_file_named_as_the_release(self):
        assert self.pick(["Other.mkv", "Film.mkv"], "Film.mkv", "", [100, 90]) == "Film.mkv"

    @pytest.mark.parametrize(
        "names",
        [
            ["Film.CD1.avi", "Film.CD2.avi"],
            ["Film.CD1[x].avi", "Film[x].CD2.avi"],
            ["VTS_01_1.VOB", "VTS_01_2.VOB"],
            ["Film I parte.avi", "Film II parte.avi"],
            [f"{i:02} - Episode {'x' * i}.mkv" for i in range(1, 7)],
        ],
    )
    def test_pieces_are_not_a_film(self, names):
        assert self.pick(names) is None

    def test_versions_and_extras_are_fine(self):
        assert self.pick(["Film HDR.mkv", "Film SDR.mkv"], sizes=[100, 90]) == "Film HDR.mkv"
        assert self.pick(["Making of.mkv", "Film (1990).mkv"], sizes=[60, 100]) == "Film (1990).mkv"
        assert self.pick(["00002.m2ts", "00010.m2ts"], sizes=[60, 100]) == "00010.m2ts"


@pytest.mark.parametrize("tail", ["-720p", "-10bit", "-480i", "-10 bit"])
def test_technical_numbers_are_not_a_range(tail):
    videos = [File(e, f"Show S01E0{e}{tail}.mkv", 5) for e in (1, 2)]
    assert pick_file(videos, 1, 3) is None
    assert pick_file(videos, 1, 2).id == 2


def test_the_largest_film_of_a_collection_may_be_another_one():
    large, small = File(1, "One.1999.mkv", 50), File(2, "Two.2003.mkv", 5)
    sample = File(3, "Two.2003.sample.mkv", 1)
    release = "Films Collection 1999-2003"
    assert pick_movie([large, small, sample], release, "2003") == small
    assert pick_movie([large, small], release, "1999") == large
    assert pick_movie([large, small], release, "2010") is None
    # a single film with extras, dated differently
    assert pick_movie([large, File(2, "Making of.mkv", 5)], "One", "2003") == large
