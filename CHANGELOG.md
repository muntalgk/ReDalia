# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.2.2] - 2027-01-02

### Added

- When no file of a torrent fits, the log says which torrent and which episode, never who asked.

### Fixed

- Many more episodes are found inside packs: files with more than one episode, seasons numbered in
  another way, names that are not all alike, and extras next to the episodes.
- Packs that state their seasons in words, such as `Stagioni 1-4`, are not offered for other seasons.
- Episodes split in parts are no longer played: Stremio plays one file for each episode and cannot join
  them, so only the first part was seen.

## [0.2.1] - 2026-12-31

### Fixed

- Real-Debrid: an attempt that fails no longer risks removing a torrent that was already there, in
  accounts with more than 2500.
- AllDebrid: when a link takes time to be made, the torrent is kept and the next attempt goes on from
  there. Accounts with too many torrents are told so.
- Two episodes of the same pack opened at the same moment no longer remove each other's torrent.
- Memory no longer grows with results that have expired.
- Cookies from the debrid services are never kept, so one can never go out with another user's request.
- Files such as `S01E02-720p` are not taken for a range of episodes, and the largest film of a
  collection is no longer played in place of the one asked for.
- Configuration page: it asks for at least one resolution, a change of language asks for a new link,
  and temporary failures are no longer blamed on the link.
- Unexpected requests and answers give a proper error, and internal errors are counted in the metrics.

### Changed

- Limits count an IPv6 network as one visitor.
- Active accounts are noted, in memory, only when metrics are on.
- A download of Dalia larger than 500 MB is refused.
- On Windows the instructions install the last release.

## [0.2.0] - 2026-12-31

### Added

- AllDebrid, next to TorBox and Real-Debrid.
- Light and dark colours on the configuration page.

### Changed

- On desktop monitors the configuration page fits in one screen, without scrolling.

## [0.1.1] - 2026-12-29

### Changed

- Films recorded in a cinema (CAM, TS, TC) are labelled `CAM` and listed last.

## [0.1.0] - 2026-12-27

### Added

- Stremio addon for the Italian releases indexed by Dalia, with TorBox or Real-Debrid.
- P2P without a debrid service, for films and single episodes, with the seeders of each release.
- Configuration page in Italian and English, with presets, custom text and a live preview.
- Configuration encrypted inside the addon link: the instance stores no API key.
- Automatic refresh of the local copy of Dalia.
- Right file picked inside season packs, whole shows and film collections, whatever way the files are
  named; a release is left out when that is not certain.
- Docker images for amd64 and arm64, and a compose file for public instances with HTTPS included.
- API compatible with Zilean, to use Dalia from other addons.
- Optional Torznab feed, for AIOStreams, Prowlarr, Sonarr and Radarr (`TORZNAB_API_ENABLED`).
- Optional anonymous usage totals for Prometheus (`METRICS_ENABLED`).
- Notice on the configuration page when a new release is out (`UPDATE_CHECK`).
