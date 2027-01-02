<div align="center">

<img src=".github/assets/banner.png" alt="ReDalia" width="720">

# ReDalia

**A Stremio addon** for Italian movies and series, through your own TorBox, Real-Debrid or AllDebrid account, or P2P without a subscription.

### [▶ Try it on the public instance](https://redalia.stream/configure)

**English** · [🇮🇹 Leggi in italiano](README.it.md)

[![CI](https://github.com/muntalgk/redalia/actions/workflows/ci.yml/badge.svg)](https://github.com/muntalgk/redalia/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.12+-7A1F3D)](pyproject.toml)
[![Docker](https://img.shields.io/badge/docker-amd64%20%7C%20arm64-7A1F3D)](https://github.com/muntalgk/redalia/pkgs/container/redalia)
[![License](https://img.shields.io/badge/license-AGPL--3.0-7A1F3D)](LICENSE)

</div>

ReDalia is a [Stremio](https://www.stremio.com) addon built on
[Dalia](https://github.com/muntalgk/Dalia), an index of Italian releases. Enter the API key of your
debrid service, or pick P2P, choose how the results should look, and install the link you get.

One instance serves any number of people, each with their own key. You can use the
[public one](https://redalia.stream/configure) or host yours. ReDalia is to Dalia what [Zilean](https://github.com/iPromKnight/zilean) is to the
Debrid Media Manager hashlists, and [other addons can search it](#use-from-other-addons) as
they do with Zilean.

```text
[TB⚡] ReDalia 2160p
📁 Fallout · S01E03
🎞️ BluRay  🎨 HDR · DV  🧬 HEVC
🎧 🇮🇹 ITA · 🇬🇧 ENG
📦 13.2 GB  🏷️ MeM.GP  🔍 Dalia
```

<img src=".github/assets/configure.en.png" alt="Configuration page: account, text of the results and live preview">

## Quick start

With [Docker](https://docs.docker.com/get-docker/):

```sh
git clone https://github.com/muntalgk/redalia
cd redalia
docker compose up -d
```

Open <http://localhost:7166>, paste your API key or pick P2P, and install the link in Stremio. To let other people
use it, see [Public instance](#public-instance).

## Features

- **TorBox, Real-Debrid and AllDebrid**, with the right file picked inside season packs, whole
  shows and film collections. When that cannot be told for sure, the release is left out.
- **P2P without debrid**: no account and no key, for films and single episodes.
- **Your text**: four presets, or your own template with a live preview.
- **Your results**: resolutions, maximum size, order and number.
- **No stored keys**: your configuration travels encrypted inside the addon link.
- **Always current**: the index is refreshed on its own when Dalia changes.
- **Anime** from the Kitsu catalogues, and specials numbered as on IMDb.

## Your choices

You set these on the [configuration page](https://redalia.stream/configure), and can change them later
from the addon's *Configure* button in Stremio.

| Choice | Options | At first |
|---|---|---|
| How to watch | TorBox, Real-Debrid, AllDebrid, or P2P without debrid. See [the differences](#the-debrid-services-differ) | TorBox |
| API key | The one of your debrid service: the page links to where it is. Not needed with P2P | |
| Text of the results | Classic, Compact, Full, Plain, or [Custom](#custom-text) | Classic |
| Resolutions | 2160p, 1440p, 1080p, 720p, 576p, 480p, and the releases that do not tell | All |
| Sort by | Quality or size | Quality |
| Results at most | From 1 to 50. An instance can [change the limit](#configuration) | 10 |
| Maximum size | In GB. Season packs whose files are not known yet are always listed | No limit |
| Releases not cached | Download them to your account when you open them. Not with P2P | Off |
| Language | Italian or English, for the page and the messages | The browser's |
| Light or dark | The colours of the page, remembered on each device | The system's |

After a change, install the new link: the old one keeps the old choices.

## How it works

```mermaid
flowchart LR
    A["Stremio asks for<br/>an episode"] --> B["ReDalia searches<br/>its copy of Dalia"]
    B --> C["The debrid service<br/>says what is cached"]
    C --> D["You choose<br/>a result"]
    D --> E["The video goes from the<br/>debrid service to you"]
```

The video never passes through the ReDalia server.

### Without debrid (P2P)

Choose *P2P - No debrid* on the configuration page: no key is needed. ReDalia gives Stremio the
torrent, and Stremio downloads it from the people who are sharing it.

- **Your IP address is visible** to whoever uses the same torrent, and while you watch you share too.
- You need a Stremio app that can play torrents.

### The debrid services differ

| | TorBox | Real-Debrid and AllDebrid |
|---|---|---|
| Before you click | Only cached releases are listed (⚡) | They do not say what is cached: ⚡ marks what is already in your account |
| After you click | Plays | Plays if cached, otherwise a short video says it is not and the torrent is removed from your account |

With the option to download uncached releases, TorBox also lists those (⏳), and on all of them a
click starts the download in your account.

AllDebrid sends you an email the first time a key is used from a new place, such as this instance:
allow the access, then try again.

> [!NOTE]
> TorBox and AllDebrid are tested against the real service. Real-Debrid is so far tested only against a simulated
> one: [reports](https://github.com/muntalgk/redalia/issues) are welcome.

## Self-hosting

### Docker

The [quick start](#quick-start) is all it takes. At first start ReDalia downloads Dalia, about 30 MB;
`http://localhost:7166/health` tells when it is ready. To change something, copy the example and
restart:

```sh
cp .env.example .env
docker compose up -d
```

| Image `ghcr.io/muntalgk/redalia` | What it is |
|---|---|
| `latest` | Last release |
| `v0.1.0` | That release |
| `edge` | Last change to `main` |

Choose one with `REDALIA_VERSION` in `.env`. To update, see [Updating](#updating).

### Windows

The same image runs on Windows 10 and 11. Install
[Docker Desktop](https://docs.docker.com/desktop/setup/install/windows-install/), open it, then run
this in PowerShell:

```powershell
docker run -d --name redalia --restart unless-stopped -p 7166:7166 -v redalia-data:/app/data ghcr.io/muntalgk/redalia:latest
```

Open <http://localhost:7166>, create the link and install it in Stremio on the same PC: other devices
need an HTTPS address. ReDalia starts again with Docker Desktop.

### Public instance

Stremio needs HTTPS for any address other than the local machine. `compose.public.yaml` adds
[Caddy](https://caddyserver.com), which takes care of the certificate. Point a domain to the machine,
open ports 80 and 443, and write in `.env`:

```sh
DOMAIN=redalia.example.com
```

```sh
docker compose -f compose.public.yaml up -d
```

<details>
<summary>With a reverse proxy you already have</summary>

Use `compose.yaml`, publish the port on this machine only (`127.0.0.1:7166:7166`), forward the domain
to it, and set in `.env`:

```sh
BASE_URL=https://redalia.example.com
FORWARDED_ALLOW_IPS=172.16.0.0/12
```

Addon links are secrets and appear in the addresses, so turn off the access log: with nginx,
`access_log off;`.

</details>

> [!IMPORTANT]
> - Back up `secret.key` in the data volume, or set `SECRET_KEY` yourself: without it, every link
>   already installed stops working.
> - Run a single process: caches and rate limits live in its memory.
> - Real-Debrid and AllDebrid may refuse requests from the addresses of some hosting providers.

### From source

With [uv](https://docs.astral.sh/uv/):

```sh
uv run --no-dev redalia
```

### Updating

When a new release is out, the configuration page says so. Links and data are kept.

| Installed with | To update |
|---|---|
| `compose.yaml` | `docker compose pull && docker compose up -d` |
| `compose.public.yaml` | `docker compose -f compose.public.yaml pull && docker compose -f compose.public.yaml up -d` |
| Windows | `docker pull ghcr.io/muntalgk/redalia:latest`, `docker rm -f redalia`, then the [first command](#windows) again |
| Source | `git pull`, then start ReDalia again |

If `REDALIA_VERSION` in `.env` names a release, such as `v0.1.0`, change it first.

Everyone who opens the page sees the notice. `UPDATE_CHECK=false` turns it off.

### Options

For a private instance, `ACCESS_PASSWORD` asks for a password before creating a link.

## Configuration

All settings are optional environment variables, explained in [`.env.example`](.env.example).

| Variable | Default | Purpose |
|---|---|---|
| `DOMAIN` | | Domain for `compose.public.yaml` |
| `BASE_URL` | from the request | Public address of the instance |
| `SECRET_KEY` | generated | Encrypts the addon links |
| `FORWARDED_ALLOW_IPS` | `127.0.0.1` | Reverse proxies to trust |
| `RATE_LIMIT` | `120` | Requests per minute, for each debrid account or address |
| `ACCESS_PASSWORD` | | Password needed to create a link |
| `DALIA_URL` | Dalia on GitHub | Address or path of the index |
| `DALIA_REFRESH_INTERVAL` | `21600` | Seconds between checks for a new index |
| `ZILEAN_API_ENABLED` | `true` | Lets [other addons](#use-from-other-addons) search Dalia as they do with Zilean |
| `TORZNAB_API_ENABLED` | `false` | Adds the [Torznab feed](#use-from-other-addons), for AIOStreams, Prowlarr, Sonarr and Radarr |
| `METRICS_ENABLED` | `false` | Anonymous usage totals for Prometheus at `/metrics` |
| `UPDATE_CHECK` | `true` | Says on the configuration page when a [new release](#updating) is out |
| `ADDON_ID`, `ADDON_NAME` | `community.redalia`, `ReDalia` | Identity of the addon |
| `MAX_RESULTS` | `50` | Most results a user can ask for |
| `HOST`, `PORT` | `0.0.0.0`, `7166` | Listen address |
| `DATA_DIR` | `data` | Index and generated key |
| `CACHE_TTL` | `300` | Seconds a cache check is reused |
| `HTTP_TIMEOUT` | `15` | Seconds to wait for debrid services |
| `LOG_LEVEL` | `info` | `debug`, `info`, `warning` or `error` |

## Custom text

Choose *Custom* on the configuration page and write the name and description of the results.

- `{variable}` is replaced by its value.
- `[[ ... ]]` disappears when all the variables inside it are empty.
- Lines left empty disappear too.

```text
📁 {title}[[ ({year})]][[ · {episode}]]
[[🎞️ {source}  ]][[🧬 {codec}]]
```

| Variable | Example |
|---|---|
| `{addon}` | ReDalia |
| `{service}`, `{service_name}` | TB, TorBox (P2P for both without debrid) |
| `{cached}` | ⚡ ready, ⏳ to be downloaded, empty when unknown |
| `{title}`, `{year}`, `{episode}` | Fallout, 1995 (movies only), S01E03 |
| `{resolution}`, `{source}`, `{hdr}`, `{codec}`, `{audio}` | 2160p, BluRay, HDR · DV, HEVC, Atmos · DD+ |
| `{languages}`, `{flags}` | 🇮🇹 ITA · 🇬🇧 ENG, 🇮🇹 🇬🇧 |
| `{size}` | 13.2 GB, or 45.0 GB (pack) when the file inside is not known yet |
| `{group}` | MeM.GP |
| `{release}`, `{filename}` | Full name of the torrent, and of the file |
| `{seeders}` | 12, only with P2P: how many people share it, according to the trackers |
| `{index}` | Dalia |

## Use from other addons

You do not need this to watch something with ReDalia: it is for people who run other addons.

[Zilean](https://github.com/iPromKnight/zilean) is a search service for torrents. Addons such as
Comet ask it "what do you have for this title?" and get a list back. ReDalia answers the same
question in the same way, but looks in Dalia. An addon that can ask Zilean can then find the Italian
releases too, without knowing that Dalia exists.

| Addon | How to add ReDalia |
|---|---|
| [Comet](https://github.com/g0ldyy/comet) | `SCRAPE_ZILEAN=true` and `ZILEAN_URL=https://redalia.example.com`. It also takes a list, to keep Zilean as well: `ZILEAN_URL='["https://zilean.example.com", "https://redalia.example.com"]'` |
| [AIOStreams](https://github.com/Viren070/AIOStreams) | Needs the Torznab feed, see below. Add the Zilean addon with `https://redalia.example.com` as its URL |

Only names, sizes and hashes from Dalia, which are already public, go through here: no API key is
asked or shown. `ZILEAN_API_ENABLED=false` turns it off.

### Torznab

Torznab is the format that Prowlarr, Sonarr and Radarr use to ask for torrents. AIOStreams uses it
too, even when it talks to Zilean. It is off: whoever runs the instance turns it on with
`TORZNAB_API_ENABLED=true`. In Prowlarr, Sonarr or Radarr, add a **Generic Torznab** or **Torznab**
indexer:

| Field | Value |
|---|---|
| URL | `https://redalia.example.com/torznab` |
| API Path | `/api` |
| API Key | leave empty |
| Categories | `2000` for films, `5000` for series |

Dalia has no seeders and no dates. Seeders are left out, and the date shown is the day the instance
downloaded the index, not the age of the release.

ReDalia is made for Stremio. Searching from Sonarr and Radarr works, but they cannot pick up new
releases on their own: without dates, the feed does not know which ones are new.

<details>
<summary>For developers</summary>

```sh
curl "http://localhost:7166/dmm/filtered?ImdbId=tt12637874&Season=1&Episode=3"
curl "http://localhost:7166/dmm/filtered?Query=fallout"
```

`Query` looks for words in the release name, in any order. `POST /dmm/search` with
`{"queryText": "fallout"}` works too. The other addresses of Zilean, such as `/imdb`, are not there.

The Torznab feed answers `t=caps`, `t=search`, `t=movie` and `t=tvsearch`, with `q`, `imdbid`, `season`,
`ep`, `cat`, `limit` (up to 1000) and `offset`:

```sh
curl "http://localhost:7166/torznab/api?t=tvsearch&imdbid=tt12637874&season=1&ep=3"
```

</details>

## Privacy

With P2P, the people who use the same torrent see your address: see
[Without debrid](#without-debrid-p2p).

The instance writes no key, link or viewer address to disk or logs. When no file of a torrent fits,
it logs the torrent and the episode, never who asked. Whoever runs it could still read
the keys that pass through: if you do not trust the operator, host your own. Your address is sent to
TorBox and Real-Debrid, which use it to pick the nearest server; AllDebrid does not ask for it. An instance may count requests and
active accounts, only as totals. It asks GitHub once a day if a new release is out: `UPDATE_CHECK=false`
turns that off. See [SECURITY.md](SECURITY.md).

## Contributing

[CONTRIBUTING.md](CONTRIBUTING.md) explains how to run the tests and where things are, and
[CHANGELOG.md](CHANGELOG.md) lists what changed. Releases under
the wrong title are reported to [Dalia](https://github.com/muntalgk/Dalia/issues).

## Disclaimer

ReDalia hosts and distributes no media: it searches an index of metadata and talks to the account you
provide. You are responsible for what you access and for following the laws of your country and the
terms of your debrid service. The project is not affiliated with Stremio, TorBox, Real-Debrid or AllDebrid.

## License

[AGPL-3.0](LICENSE). The configuration page uses
[Bricolage Grotesque](https://github.com/ateliertriay/bricolage), under the
[SIL Open Font License](redalia/static/font-license.txt).
