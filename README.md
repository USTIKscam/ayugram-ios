# AyuGram iOS port workspace

This project tracks the implementation, source audit, and reproducible CI configuration for an unofficial iOS client based on Telegram-iOS. Upstream source trees are fetched at the revisions recorded in `UPSTREAM_LOCK.json` and are intentionally excluded from this repository's own Git history.

## Build status

No application changes have passed the upstream baseline build gate yet. See [PROGRESS.md](PROGRESS.md), [BLOCKERS.md](BLOCKERS.md), and [docs/BUILD.md](docs/BUILD.md).

## Workflows

- `Source audit` runs on manually requested CI only and verifies the Android preference source ledger.
- `iOS Simulator baseline` manually builds the pinned upstream baseline for the iOS Simulator.
- `iOS device IPA` manually builds a device IPA using owner-supplied signing assets. It is not automatically released or published.

The macOS workflows use GitHub-hosted `xcode-27` runners. Private-repository compute may consume included billing allowance or incur charges. Do not dispatch them until the repository owner has reviewed the available budget.

## Configuration

The workflows require repository secrets `TG_API_ID` and `TG_API_HASH`, plus repository variables `APP_BUNDLE_ID` and `APP_URL_SCHEME`. Device IPA also requires the owner's `APPLE_TEAM_ID` and a protected signing bundle. Never commit generated build configuration, signing material, API credentials, login codes, or provisioning data.
