# Contributing

Issues and pull requests are welcome, in English or Italian. Please follow the
[code of conduct](CODE_OF_CONDUCT.md).

You need [uv](https://docs.astral.sh/uv/). It installs Python and everything else.

```sh
uv sync
uv run redalia          # http://localhost:7166
```

Before opening a pull request:

```sh
uv run ruff format
uv run ruff check
uv run pytest
```

The tests never use the network: `tests/conftest.py` builds a small Dalia and answers in place of
TorBox, Real-Debrid, AllDebrid and Cinemeta. Every fix should come with the test that would have caught it.

To try a change against the real TorBox, put your API key in a file outside the repository. The
script removes from the account the torrents it adds.

```sh
uv run scripts/check_live.py path/to/key-file
```

## Where things are

| Path | What it does |
|---|---|
| `redalia/app.py` | Routes: addon, configuration, Zilean and Torznab APIs |
| `redalia/torznab.py` | Torznab: reading requests, writing the XML |
| `redalia/streams.py` | From a request to the list of results, and from a click to a link |
| `redalia/catalogue.py` | Local copy of Dalia: download, refresh, queries |
| `redalia/debrid/` | One client per debrid service, all behind `base.py` |
| `redalia/p2p.py` | Results without a debrid service: trackers, and which releases are safe to list |
| `redalia/seeders.py` | Asks the trackers how many people share each release, for P2P |
| `redalia/releases.py` | Reads release names: quality, languages, group |
| `redalia/episodes.py` | Picks the file inside a torrent, or none when unsure |
| `redalia/formatter.py` | Template language and presets |
| `redalia/metadata.py` | Titles, Kitsu ids and specials |
| `redalia/config.py` | User choices and their encryption |
| `redalia/updates.py` | Checks if a new release is out |
| `redalia/settings.py` | Environment variables, documented in `.env.example` |
| `redalia/static/` | Configuration page, logo and error videos |
| `scripts/check_live.py` | Tries the addon against the real TorBox |
| `scripts/build_assets.py` | Rebuilds the logo and the error videos |

To add a debrid service, implement `Debrid` from `redalia/debrid/base.py` and list it in
`redalia/debrid/__init__.py`, in the `service` field of `redalia/config.py` and on the
configuration page.

## Releases

Move the notes in `CHANGELOG.md` under the new version, update `version` in `pyproject.toml`, run
`uv lock`, and push a tag such as `v0.2.0`. GitHub Actions publishes the Docker image and the GitHub
release. Every change to `main` is published as the `edge` image.

## Wrong titles

A release listed under the wrong movie or episode is a mistake in the index: report it to
[Dalia](https://github.com/muntalgk/Dalia/issues).
