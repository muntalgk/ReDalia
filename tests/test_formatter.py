import pytest

from redalia.formatter import PRESETS, Card, Template, TemplateError, format_size
from redalia.releases import parse_tags


def card(**changes):
    name = "Fallout.S01E03.2160p.BluRay.HDR.DV.ITA.ENG.H265-MeM.GP"
    values = {
        "addon": "ReDalia", "service": "TB", "service_name": "TorBox", "cached": True,
        "title": "Fallout", "release": name, "tags": parse_tags(name), "season": 1, "episode": 3,
        "size": int(13.2 * 2**30),
    }  # fmt: skip
    return Card(**values | changes)


def test_the_classic_preset():
    name, description = (Template(t).render(card().values()) for t in PRESETS["classic"])
    assert name == "[TB⚡] ReDalia 2160p"
    assert description == (
        "📁 Fallout · S01E03\n"
        "🎞️ BluRay  🎨 HDR · DV  🧬 HEVC\n"
        "🎧 🇮🇹 ITA · 🇬🇧 ENG\n"
        "📦 13.2 GB  🏷️ MeM.GP  🔍 Dalia"
    )


@pytest.mark.parametrize("preset", PRESETS)
def test_presets_leave_no_debris_when_little_is_known(preset):
    bare = card(tags=parse_tags("Fallout"), release="Fallout", size=0, season=None, episode=None)
    for template in PRESETS[preset]:
        text = Template(template).render(bare.values())
        assert text
        assert not any(mark in text for mark in ("{", "}", "[[", "]]", "\n\n", "None"))


def test_optional_parts():
    template = Template("{title}[[ ({year})]][[ {year}{size}]]")
    assert template.render({"title": "A", "year": "", "size": "1 GB"}) == "A 1 GB"


def test_brackets_around_a_variable_in_an_optional_part():
    template = Template("[[[{service}]]] x")
    assert template.render({"service": "TB"}) == "[TB] x"
    assert template.render({"service": ""}) == " x"


def test_values_are_not_templates():
    assert Template("{title}").render({"title": "{year}", "year": "1999"}) == "{year}"


def test_unknown_variable():
    with pytest.raises(TemplateError, match="peers"):
        Template("{peers}")


@pytest.mark.parametrize("preset", PRESETS)
def test_seeders_are_shown_only_when_known(preset):
    description = Template(PRESETS[preset][1])
    assert "👤 12" in description.render(card(seeders=12).values())
    assert "👤 0" in description.render(card(seeders=0).values())
    assert "👤" not in description.render(card().values())


def test_pack_size_is_marked():
    assert card(size=2**30, is_whole_pack=True).values()["size"] == "1.0 GB (pack)"


def test_format_size():
    assert [format_size(n) for n in (0, 512, 1536, 2 * 2**40)] == ["", "512 B", "1.5 KB", "2.0 TB"]
