# License audit

Audit date 2026-12-16. Source revisions are listed in `../UPSTREAM_LOCK.json`.

- AyuGram4A pinned root `LICENSE` is GNU GPL version 2. File-level notices and bundled third-party licenses still need inventory.
- Telegram's official applications page lists Telegram for iOS under GNU GPL v2 or later. The pinned checkout does not contain a root `LICENSE` file, so preserve the official page as the license reference and verify all submodule notices independently: [Telegram apps](https://telegram.org/apps).
- Telegram-iOS recursively checked-out submodules and AyuGram bundled third-party code have independent licenses. `UPSTREAM_SUBMODULES.json` records exact iOS submodule commits. Generate and review a complete third-party license inventory before release.
- AyuGram proprietary submodule at `TMessagesProj/src/main/java/com/radolyn/ayugram/proprietary` was intentionally not fetched. Public code imports `AyuMessageUtils` from that package in `AyuMessagesController.java` and `AyuMessageHistory.java`. Its implementation is unavailable by design, so those operations are a documented source gap.
- `android_license_inventory.csv` lists 52 Android checkout files named `LICENSE`, `NOTICE`, or `COPYING`. The opening headers were rechecked for GPL/GFDL/LGPL, NSPR, WebRTC and public-domain notices. AyuGram4A root and FFmpeg GPLv2 notices are GPL-2.0. ExoPlayer `COPYING.FDL` is GFDL-1.2. The G.722 notice places the listed author contributions in the public domain but also refers to CMU 1993 code. The notice alone does not establish whether that code remains in the checked-in implementation or how it was incorporated. The primary WebRTC third-party notice lists G.722 encoder/decoder files with the same CMU 1993 attribution, and the source header describes the implementation as based in part on that codec. See [WebRTC third-party notice](https://webrtc.googlesource.com/src//%2B/1deb4f8adeac3cce9565c4a22ad17fa644893e18/modules/third_party/g722/LICENSE) and [WebRTC encoder source](https://webrtc.googlesource.com/src/webrtc/%2B/f54860e9ef0b68e182a01edc994626d21961bc4b/modules/audio_coding/codecs/g722/g722_encode.c). This confirms the code provenance includes a CMU-derived component, while the standalone terms for that component remain unresolved. Keep this as a distribution review blocker pending legal clearance or proof that the files are excluded. The inventory excludes source files without separately named notices and generated binaries. It is not a full compatibility analysis or legal advice.
- No Android source or assets are copied into iOS at this stage.
- Preserve notices, attribution, source availability, and applicable scripts under GPL. Confirm compatibility before shipping.

Release blocker: exhaustive license inventory and distribution review remain incomplete.

## iOS inventory update — 2026-12-19

The pinned Telegram-iOS checkout at SHA `4334a025cfdfcbf10ed5d98d5f07914797e7c19f` and its 14 locked submodules were scanned for files named `LICENSE*`, `NOTICE*`, and `COPYING*`. The resulting 60 paths are listed in `ios_license_inventory.csv`. `license_hint` is a text-pattern/SPDX hint only, not a legal classification. Every row remains `PENDING_MANUAL_COMPATIBILITY_REVIEW`. This filename inventory does not include all source-level notices, generated binaries, or prove which packages are linked into the final app. Release compatibility review remains open.

## WebRTC G.722 build-scope check — 2026-12-19

The pinned iOS WebRTC Bazel file includes both G.722 codec implementation files in `webrtc_sources`, then in `raw_combined_cpp_sources`; the `webrtc` `cc_library` compiles that source list. The pinned `TgVoipWebrtc` Bazel target depends on `//third-party/webrtc`. Therefore G.722 is present in the call-stack dependency graph. This source-level check does not establish final object retention after link-time optimization, and it does not resolve the CMU-derived code's standalone terms. Do not rely on the possibility of dead stripping to clear distribution. Obtain legal review or deliberately remove/replace the component, then validate call compatibility and notices.
