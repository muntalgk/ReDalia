import pytest

from redalia.catalogue import Torrent
from redalia.config import UserConfig
from redalia.metadata import Media
from redalia.releases import (
    guess_title,
    is_cam,
    merge_tags,
    parse_tags,
)
from redalia.streams import Streams


def test_a_full_name():
    tags = parse_tags(
        "Servant.S04E01.ITA-ENG.2160p.ATVP.WEB-DL.DDP5.1.Atmos.HDR.DV.H.265-gatto.mkv"
    )
    assert (tags.resolution, tags.source, tags.codec) == ("2160p", "WEB-DL", "HEVC")
    assert (tags.group, tags.hdr, tags.audio) == ("gatto", ["HDR", "DV"], ["Atmos", "DD+"])
    assert tags.languages == ["ITA", "ENG"]


@pytest.mark.parametrize(
    ("name", "group"),
    [
        ("Film.2020.1080p.E-AC3-AC3.ITA.ENG.SUBS", ""),
        ("Film 2020 1080p BluRay-VeryLongNa...", ""),
        ("Film.2020.WEB-DL", ""),
        ("Film.2020.x265.AAC-V3SP4EV3R", "V3SP4EV3R"),
        ("Tre.di.troppo (2023) iTA.WEBDL.1080p.x264-Dr4gon", "Dr4gon"),
    ],
)
def test_release_group(name, group):
    assert parse_tags(name).group == group


@pytest.mark.parametrize(
    ("name", "audio"),
    [
        ("Film DTS-HD MA 5.1", ["DTS-HD"]),
        ("Film DTS 5.1 AC3", ["DTS", "DD"]),
        ("Film EAC3", ["DD+"]),
        ("Film TrueHD Atmos", ["Atmos", "TrueHD"]),
    ],
)
def test_audio(name, audio):
    assert parse_tags(name).audio == audio


def test_the_file_completes_the_torrent():
    tags = merge_tags("Show.S01.HDR.ITA.ENG-GRP", "Show/Show.S01E01.1080p.x264.mkv")
    assert (tags.resolution, tags.codec, tags.hdr, tags.group) == ("1080p", "AVC", ["HDR"], "GRP")
    assert tags.languages == ["ITA", "ENG"]


@pytest.mark.parametrize(
    ("name", "title"),
    [
        ("12.Monkeys.S03.1080p.ITA", "12 Monkeys"),
        ("El Clan (2015) ITA SPA", "El Clan"),
        ("Un Passo Dal Cielo S01e01 [SATrip]", "Un Passo Dal Cielo"),
        ("1917.2019.1080p", "1917"),
        ("Senza fine", "Senza fine"),
    ],
)
def test_guess_title(name, title):
    assert guess_title(name) == title


@pytest.mark.parametrize(
    "name",
    [
        "Taken La Vendetta 2012 iTALiAN MD TS XviD-BmA",
        "Avengers: Endgame (2019) HDTS 1080p [ITA MD] [ENG LD]",
        "Eternals (2021) 720p HDCAM ITA ENG",
        "Hop 2011 iTALiAN iNTERNAL LD TELESYNC XviD-ZEN",
        "hairspray-2007.italian.ld.ts.xvid-silent.avi",
        "1917.2019.iTALiAN.MD.TS.XviD-iSTANCE",
        "Venom The Last Dance (2024)mkv 720p CAM WEB-DL ITA H264",
        "Madagascar.2.2008.iTALiAN.LD.TC.XviD-SiLENT",
        "[MD.CAM XviD - ITA - MyA] Vincere (2009)",
        "Hannah Montana The Movie [DivX-ITA]CAM.2009..ReLiSh..",
        "The Lone Ranger 2013 iTA MDCAM hx264 byTempesta70",
        "Black.Panther.2022.iTALiAN.MD.1080p.TC.x264-WRS",
    ],
)
def test_recorded_in_a_cinema(name):
    assert parse_tags(name).source == "CAM"
    assert merge_tags(name, "film.BluRay.mkv").source == "CAM"


@pytest.mark.parametrize(
    "name",
    [
        "Zodiac.2007.TC.4K.HDR.DV.2160p.BDRemux Ita Eng x265-NAHOM",
        "Malena.2000.UNCUT.BD.REMUX.H264.1080p.DHD(Ita).Mysilu.ts",
        "Smog 1962 ITA SUB ENG, ITA Telecine XviD",
        "Cam.2018.ITA.ENG.1080p.WEBMux.x264-Morpheus.mkv",
        "Body Cam (2020 ITA)[WEBRip-XviD-Ac3 5.1]",
        "The Walking Dead S01e06 [Mux - XviD - Ita Mp3] TS-19",
        "Collateral - BD Rip ITA-Eng HD [Mkv-X264_AC3-ITA_AAC-Eng_Sub] TS",
        "Camera Cafe 2012 1080p ITA",
        "Come.ti.spaccio.la.famiglia.2013.ITA.ENG.TC.1080p.TuttoHD.info.m",
        "Cam 2018 iTALiAN XviD",
        "Il Padrino 1972 iTALiAN 720p BluRay x264-SVD[Area51-ts com]",
        "The.Wolf.of.Wall.Street.2013.iTALiAN.MD.DVDSCR.x264-REV",
    ],
)
def test_not_recorded_in_a_cinema(name):
    assert not is_cam(name)


@pytest.mark.parametrize("sort", ["quality", "size"])
def test_cinema_recordings_go_last(sort):
    config = UserConfig(service="torbox", api_key="key", sort=sort)
    names = ["Film 2019 HDTS 2160p ITA MD", "Film 2019 ITA XviD", "Film 2019 720p BluRay ITA"]
    torrents = [Torrent(str(i) * 40, "tt1", name, 9 - i) for i, name in enumerate(names)]
    ranked = Streams._rank(None, torrents, config)
    media = Media("movie", "tt1")
    for results in (ranked, Streams._rank_results(ranked, config, media)):
        assert results[-1].torrent.name == names[0]
