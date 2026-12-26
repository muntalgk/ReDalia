import pytest

from redalia.releases import (
    guess_title,
    merge_tags,
    parse_tags,
)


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
