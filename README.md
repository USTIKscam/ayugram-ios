# AyuGram iOS port workspace

This project tracks the implementation, source audit, and reproducible CI configuration for an unofficial iOS client based on Telegram-iOS. Upstream source trees are fetched at the revisions recorded in `UPSTREAM_LOCK.json` and are intentionally excluded from this repository's own Git history.

## Build status

The upstream baseline device IPA was built and the user reported installing it on an iPhone. It was still ordinary Telegram. The AyuGram port is in progress. See [PROGRESS.md](PROGRESS.md), [BLOCKERS.md](BLOCKERS.md), and [docs/BUILD.md](docs/BUILD.md).

## Workflows

- `Source audit` runs on manually requested CI only and verifies the Android preference source ledger.
- `iOS Simulator baseline` manually builds the pinned upstream baseline for the iOS Simulator.
- `iOS device IPA` manually builds a device IPA using owner-supplied signing assets. It is not automatically released or published.
- `iOS AyuGram filter model tests` runs the Foundation-only filter unit tests on a standard GitHub-hosted macOS runner.

The app build workflows use GitHub-hosted `xcode-27` runners. The small model test workflow uses standard `macos-26`. For a public repository, standard hosted-runner usage follows GitHub's current public-repository policy. Do not select paid larger runners.

## Configuration

The workflows require repository secrets `TG_API_ID` and `TG_API_HASH`, plus repository variables `APP_BUNDLE_ID` and `APP_URL_SCHEME`. Device IPA also requires the owner's `APPLE_TEAM_ID` and a protected signing bundle. Never commit generated build configuration, signing material, API credentials, login codes, or provisioning data.

## License and upstream credits

Port-specific source and project changes in this repository are distributed under GPL-2.0-only. The full license text is in [LICENSE](LICENSE). The iOS client is based on [Telegram-iOS](https://github.com/TelegramMessenger/Telegram-iOS), with AyuGram behavior audited against [AyuGram4A](https://github.com/AyuGram/AyuGram4A). The Android reference describes AyuGram4A as a fork of [exteraGram](https://github.com/exteraSquad/exteraGram) with patches from [Telegraher](https://github.com/nikitasius/Telegraher).

Upstream source checkouts and their licenses are pinned in `UPSTREAM_LOCK.json` and fetched separately. Notices shipped with Telegram-iOS, Android reference code, and third-party dependencies remain applicable. Review those notices before redistributing a built app. This project is unofficial and is not endorsed by Telegram or the upstream projects.
