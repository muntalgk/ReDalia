import pytest
from pydantic import ValidationError

from redalia.config import ConfigCodec, UserConfig
from redalia.settings import Settings


def test_round_trip_hides_the_key():
    codec = ConfigCodec("a" * 32)
    config = UserConfig(service="torbox", api_key="my-secret-key", max_results=5)
    token = codec.encode(config)
    assert codec.decode(token) == config
    assert "my-secret-key" not in token
    assert "my-secret-key" not in repr(config)


def test_bad_tokens():
    token = ConfigCodec("a" * 32).encode(UserConfig(service="torbox", api_key="k"))
    codec = ConfigCodec("b" * 32)
    assert [codec.decode(t) for t in (token, token[:-5], "favicon.ico", "è", "")] == [None] * 5


@pytest.mark.parametrize(
    "bad",
    [
        {"service": "other"},
        {"api_key": "a b\r\nX: y"},
        {"preset": "nope"},
        {"preset": "custom", "name_template": " "},
        {"preset": "custom", "name_template": "{nope}"},
        {"resolutions": ["8K"]},
        {"max_results": 0},
        {"surprise": 1},
    ],
)
def test_invalid_config(bad):
    with pytest.raises(ValidationError):
        UserConfig(**{"service": "torbox", "api_key": "k"} | bad)


def test_the_secret_key_is_created_once(tmp_path):
    settings = Settings(_env_file=None, secret_key="", data_dir=tmp_path / "data")
    key = settings.load_secret_key()
    assert len(key) == 64
    assert settings.load_secret_key() == key
    assert (tmp_path / "data/secret.key").stat().st_mode & 0o077 == 0


def test_settings_reject_mistakes():
    for bad in ({"secret_key": "short"}, {"base_url": "redalia.example.com"}):
        with pytest.raises(ValidationError):
            Settings(_env_file=None, **bad)
