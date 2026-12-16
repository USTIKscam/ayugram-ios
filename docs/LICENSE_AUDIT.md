# License audit

Audit date 2026-12-16. Source revisions are listed in `../UPSTREAM_LOCK.json`.

- AyuGram4A pinned root `LICENSE` is GNU GPL version 2. File-level notices and bundled third-party licenses still need inventory.
- Telegram's official applications page lists Telegram for iOS under GNU GPL v2 or later. The pinned checkout does not contain a root `LICENSE` file, so preserve the official page as the license reference and verify all submodule notices independently: [Telegram apps](https://telegram.org/apps).
- Telegram-iOS recursively checked-out submodules and AyuGram bundled third-party code have independent licenses. `UPSTREAM_SUBMODULES.json` records exact iOS submodule commits. Generate and review a complete third-party license inventory before release.
- AyuGram proprietary submodule at `TMessagesProj/src/main/java/com/radolyn/ayugram/proprietary` was intentionally not fetched. Public code imports `AyuMessageUtils` from that package in `AyuMessagesController.java` and `AyuMessageHistory.java`. Its implementation is unavailable by design, so those operations are a documented source gap.
- `android_license_inventory.csv` lists 52 Android checkout files named `LICENSE`, `NOTICE`, or `COPYING` and a preliminary license-family classification based on their opening text. Twelve entries remain marked `needs manual review`. The inventory does not include source files without a separately named notice, generated binaries, or a full compatibility analysis, and it is not legal advice.
- No Android source or assets are copied into iOS at this stage.
- Preserve notices, attribution, source availability, and applicable scripts under GPL. Confirm compatibility before shipping.

Release blocker: exhaustive license inventory and distribution review remain incomplete.
