"""What each user chooses, and how it travels encrypted inside the addon URL."""

import base64
import hashlib
import json
import zlib
from typing import Literal

from cryptography.fernet import Fernet, InvalidToken
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from redalia import p2p
from redalia.formatter import PRESETS, Template, TemplateError
from redalia.releases import OTHER_RESOLUTION, RESOLUTIONS

TEMPLATE_MAX = 1000


class UserConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    service: Literal["torbox", "realdebrid", "alldebrid", "p2p"]
    api_key: str = Field(default="", max_length=200, pattern=r"^[A-Za-z0-9_.\-]*$", repr=False)
    language: Literal["it", "en"] = "it"

    preset: str = "classic"
    name_template: str = Field(default="", max_length=TEMPLATE_MAX)
    description_template: str = Field(default="", max_length=TEMPLATE_MAX)

    resolutions: list[str] = Field(default_factory=list, max_length=10)  # empty: all of them
    sort: Literal["quality", "size"] = "quality"
    max_results: int = Field(default=10, ge=1, le=100)
    max_size_gb: float = Field(default=0, ge=0, le=1000)  # 0: no limit
    uncached: bool = False

    @field_validator("api_key", mode="before")
    @classmethod
    def _strip(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("resolutions")
    @classmethod
    def _known_resolutions(cls, value: list[str]) -> list[str]:
        if unknown := set(value) - {*RESOLUTIONS, OTHER_RESOLUTION}:
            raise ValueError(f"unknown resolution: {', '.join(sorted(unknown))}")
        return value

    @model_validator(mode="after")
    def _no_key_without_debrid(self) -> "UserConfig":
        if self.service == p2p.SERVICE:
            self.api_key = ""
        return self

    @model_validator(mode="after")
    def _valid_templates(self) -> "UserConfig":
        if self.preset != "custom":
            if self.preset not in PRESETS:
                raise ValueError(f"unknown preset: {self.preset}")
            self.name_template = self.description_template = ""
        else:
            if not self.name_template.strip():
                raise ValueError("the name template is empty")
            try:
                self.templates()
            except TemplateError as exc:
                raise ValueError(str(exc)) from exc
        return self

    def templates(self) -> tuple[Template, Template]:
        name, description = PRESETS.get(
            self.preset, (self.name_template, self.description_template)
        )
        return Template(name), Template(description)

    @property
    def account(self) -> str:
        """Identifies the debrid account in caches without holding the key itself."""
        return hashlib.sha256(f"{self.service}:{self.api_key}".encode()).hexdigest()


class ConfigCodec:
    """Turns a :class:`UserConfig` into an opaque, authenticated token and back."""

    def __init__(self, secret_key: str):
        self._fernet = Fernet(
            base64.urlsafe_b64encode(hashlib.sha256(secret_key.encode()).digest())
        )

    def encode(self, config: UserConfig) -> str:
        data = config.model_dump(exclude_defaults=True)
        raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()
        return self._fernet.encrypt(zlib.compress(raw, 9)).decode().rstrip("=")

    def decode(self, token: str) -> UserConfig | None:
        """None when the token is damaged or was made with another secret key."""
        try:
            raw = self._fernet.decrypt(token + "=" * (-len(token) % 4))
            return UserConfig.model_validate_json(zlib.decompress(raw))
        except (InvalidToken, ValueError, zlib.error):
            return None
