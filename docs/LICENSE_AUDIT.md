# License audit

Audit date 2026-12-16. Source revisions are listed in `../UPSTREAM_LOCK.json`.

- AyuGram4A pinned root `LICENSE` is GNU GPL version 2. File-level notices and bundled third-party licenses still need inventory.
- Telegram's official applications page lists Telegram for iOS under GNU GPL v2 or later. The pinned checkout does not contain a root `LICENSE` file, so preserve the official page as the license reference and verify all submodule notices independently: [Telegram apps](https://telegram.org/apps).
- Telegram-iOS recursively checked-out submodules and AyuGram bundled third-party code have independent licenses. `UPSTREAM_SUBMODULES.json` records exact iOS submodule commits. Generate and review a complete third-party license inventory before release.
- AyuGram proprietary submodule at `TMessagesProj/src/main/java/com/radolyn/ayugram/proprietary` was intentionally not fetched. Public code imports `AyuMessageUtils` from that package in `AyuMessagesController.java` and `AyuMessageHistory.java`. Its implementation is unavailable by design, so those operations are a documented source gap.
- `android_license_inventory.csv` lists 52 Android checkout files named `LICENSE`, `NOTICE`, or `COPYING`. The opening headers were rechecked for GPL/GFDL/LGPL, NSPR, WebRTC and public-domain notices. AyuGram4A root and FFmpeg GPLv2 notices are GPL-2.0. ExoPlayer `COPYING.FDL` is GFDL-1.2. The G.722 notice places the listed author contributions in the public domain but also refers to CMU 1993 code. The notice alone does not establish whether that code remains in the checked-in implementation or how it was incorporated. Trace the upstream WebRTC file history and source provenance before any distribution decision. The inventory excludes source files without separately named notices and generated binaries. It is not a full compatibility analysis or legal advice.
- No Android source or assets are copied into iOS at this stage.
- Preserve notices, attribution, source availability, and applicable scripts under GPL. Confirm compatibility before shipping.

Release blocker: exhaustive license inventory and distribution review remain incomplete.
