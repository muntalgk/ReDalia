"""Instance settings, read from the environment or from ``.env``."""

import secrets
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DALIA_URL = "https://raw.githubusercontent.com/muntalgk/Dalia/main/torrents.db"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)

    addon_id: str = "community.redalia"
    addon_name: str = "ReDalia"

    host: str = "0.0.0.0"  # noqa: S104 - meant to run in a container
    port: int = 7166
    base_url: str = ""
    forwarded_allow_ips: str = "127.0.0.1"

    secret_key: str = Field(default="", repr=False)
    access_password: str = Field(default="", repr=False)
    rate_limit: int = Field(default=120, ge=0)

    data_dir: Path = Path("data")
    dalia_url: str = DALIA_URL
    dalia_refresh_interval: int = Field(default=21600, ge=60)
    zilean_api_enabled: bool = True
    torznab_api_enabled: bool = False
    metrics_enabled: bool = False
    update_check: bool = True

    max_results: int = Field(default=50, ge=1, le=100)
    cache_ttl: int = Field(default=300, ge=0)
    http_timeout: float = Field(default=15, gt=0)
    log_level: Literal["debug", "info", "warning", "error"] = "info"

    @field_validator("base_url")
    @classmethod
    def _no_trailing_slash(cls, value: str) -> str:
        if value and not value.startswith(("http://", "https://")):
            raise ValueError("must start with http:// or https://")
        return value.rstrip("/")

    @field_validator("log_level", mode="before")
    @classmethod
    def _lower(cls, value: str) -> str:
        return value.lower()

    @field_validator("secret_key")
    @classmethod
    def _long_enough(cls, value: str) -> str:
        if value and len(value) < 32:
            raise ValueError("must be at least 32 characters, e.g. from `openssl rand -hex 32`")
        return value

    def load_secret_key(self) -> str:
        """The configured key, or one generated on first start and kept in ``data_dir``."""
        if self.secret_key:
            return self.secret_key
        path = self.data_dir / "secret.key"
        if not path.exists():
            self.data_dir.mkdir(parents=True, exist_ok=True)
            path.touch(mode=0o600)
            path.write_text(secrets.token_hex(32))
        key = path.read_text().strip()
        if len(key) < 32:
            raise ValueError(f"{path} is damaged: delete it or set SECRET_KEY")
        return key
