"""The text of each result: a tiny template language and the built-in presets.

``{variable}`` is replaced by its value. ``[[ ... ]]`` marks an optional part, dropped when
every variable inside it is empty. Lines left blank disappear.
"""

import re
from dataclasses import dataclass, field

from redalia.releases import FLAGS, Tags

VARIABLES = (
    "addon", "service", "service_name", "cached", "title", "year", "episode", "resolution",
    "source", "hdr", "codec", "audio", "languages", "flags", "size", "group", "release",
    "filename", "seeders", "index",
)  # fmt: skip

PRESETS = {  # name -> (name template, description template)
    "classic": (
        "[{service}{cached}] {addon}[[ {resolution}]]",
        "📁 {title}[[ ({year})]][[ · {episode}]]\n"
        "[[🎞️ {source}  ]][[🎨 {hdr}  ]][[🧬 {codec}]]\n"
        "🎧 {languages}\n"
        "[[📦 {size}  ]][[👤 {seeders}  ]][[🏷️ {group}  ]]🔍 {index}",
    ),
    "compact": (
        "{addon}[[ {resolution}]] {cached}",
        "{title}[[ {episode}]]\n"
        "[[{size}  ]][[👤 {seeders}  ]][[{source}  ]][[{hdr}  ]][[{codec}  ]]{flags}",
    ),
    "full": (
        "[{service}{cached}] {addon}\n[[{resolution}]][[ {hdr}]]",
        "🎬 {title}[[ ({year})]][[ · {episode}]]\n"
        "[[🎞️ {source}  ]][[🧬 {codec}  ]][[🔊 {audio}]]\n"
        "🗣️ {languages}\n"
        "[[💾 {size}  ]][[👤 {seeders}  ]][[🏷️ {group}  ]]🔍 {index}\n"
        "📄 {release}",
    ),
    "plain": (
        "{addon} {service}[[ {resolution}]]",
        "{release}\n[[{size}  ]][[👤 {seeders}]]",
    ),
}

_VARIABLE_RE = re.compile(r"\{(\w+)\}")
_OPTIONAL_RE = re.compile(r"\[\[(.*?)\]\](?!\])", re.S)


class TemplateError(ValueError):
    """The template uses a variable that does not exist."""


class Template:
    def __init__(self, text: str):
        if unknown := set(_VARIABLE_RE.findall(text)) - set(VARIABLES):
            raise TemplateError(f"unknown variable: {', '.join(sorted(unknown))}")
        # re.split alternates plain text and the content of each optional part
        self._parts = _OPTIONAL_RE.split(text)

    def render(self, values: dict[str, str]) -> str:
        out = []
        for i, part in enumerate(self._parts):
            names = _VARIABLE_RE.findall(part)
            if i % 2 and names and not any(values.get(name) for name in names):
                continue
            out.append(_VARIABLE_RE.sub(lambda m: values.get(m[1], ""), part))
        lines = (line.rstrip() for line in "".join(out).splitlines())
        return "\n".join(line for line in lines if line)


@dataclass
class Card:
    """Everything a template can show about one result."""

    addon: str
    service: str
    service_name: str
    cached: bool | None  # None: the service does not tell
    title: str
    release: str
    tags: Tags = field(default_factory=Tags)
    year: str = ""
    season: int | None = None
    episode: int | None = None
    size: int = 0
    is_whole_pack: bool = False  # the size is the pack's, the file is not known yet
    filename: str = ""
    seeders: int | None = None  # None: not asked, or no tracker answered

    def values(self) -> dict[str, str]:
        size = format_size(self.size)
        if size and self.is_whole_pack:
            size += " (pack)"
        return {
            "addon": self.addon,
            "service": self.service,
            "service_name": self.service_name,
            "cached": {True: "⚡", False: "⏳", None: ""}[self.cached],
            "title": self.title,
            "year": self.year,
            "episode": (
                "" if self.episode is None else f"S{self.season or 0:02d}E{self.episode:02d}"
            ),
            "resolution": self.tags.resolution,
            "source": self.tags.source,
            "hdr": " · ".join(self.tags.hdr),
            "codec": self.tags.codec,
            "audio": " · ".join(self.tags.audio),
            "languages": " · ".join(f"{FLAGS[k]} {k}" for k in self.tags.languages),
            "flags": " ".join(FLAGS[k] for k in self.tags.languages),
            "size": size,
            "group": self.tags.group,
            "release": self.release,
            "filename": self.filename.rsplit("/", 1)[-1],
            "seeders": "" if self.seeders is None else str(self.seeders),
            "index": "Dalia",
        }


def format_size(size: float) -> str:
    if not size:
        return ""
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024:
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} TB"
