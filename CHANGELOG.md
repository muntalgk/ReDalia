# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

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
