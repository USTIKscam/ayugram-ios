# Source audit status

Pinned source SHA is in `../UPSTREAM_LOCK.json`.

## Code-verified AyuConfig preferences

`AyuConfig.java` declares preference reads. `docs/ANDROID_FEATURES.csv` enumerates discovered keys and records their source activities. These are code findings only. Runtime defaults and observed behavior remain unverified.

Key declarations are in `TMessagesProj/src/main/java/com/radolyn/ayugram/AyuConfig.java` lines 69–224. Main screen behavior is in `ui/preferences/AyuGramPreferencesActivity.java`, saving options in `ui/preferences/MessageSavingPreferencesActivity.java`, filters in `ui/preferences/RegexFiltersPreferencesActivity.java`, and sync in `ui/preferences/AyuSyncPreferencesActivity.java`.

## Known risk classifications

- Presence/read/upload status controls: feature port is in scope after the first installation baseline. Preserve ordinary Telegram defaults, expose account-local controls, and verify exact server-side effects before release.
- Deleted-message, history and TTL behavior: feature port is in scope after baseline. Recreate user-configurable behavior as closely as iOS permits, keep retention visible and bounded, and document platform/API differences. Public AyuHistoryHook implementation is unavailable.
- Sponsored-message suppression: feature port is in scope after baseline. Filter only identified sponsored entries locally unless a separately audited network behavior proves otherwise.
- Local premium scenarios: feature parity is in scope where feasible. Keep server entitlements and server-enforced limits truthful. A local presentation mode must not be described as paid Premium access.
- AyuSync: SOURCE_GAP pending a separate backend protocol audit. No endpoint or token is enabled in the iOS app.
- Regex filters: the Android source predicate does not exempt sponsored messages. The iOS overlay ports local text matching to chat-list previews, open-chat rendering and in-chat automatic prefetch. A separate setting hides official sponsored entries in cloud history and previews. Regex input is bounded and does not change server state. App compilation and device verification remain pending.
- UI assets: do not copy; rebuild with native iOS components and independently licensed assets.
- G.722: the license inventory found a notice referring to CMU 1993 code in WebRTC. The current record does not resolve source provenance or whether that component remains linked. The primary WebRTC license notice lists encoder/decoder files with CMU 1993 attribution, and the encoder header says the code is based in part on the CMU codec. See the [license notice](https://webrtc.googlesource.com/src//%2B/1deb4f8adeac3cce9565c4a22ad17fa644893e18/modules/third_party/g722/LICENSE) and [source](https://webrtc.googlesource.com/src/webrtc/%2B/f54860e9ef0b68e182a01edc994626d21961bc4b/modules/audio_coding/codecs/g722/g722_encode.c). The attribution is confirmed; standalone terms for the CMU-derived portion are not. Treat distribution as blocked pending legal clearance or verified exclusion from the product build.

## Coverage limitations

This is an initial source-ledger, not exhaustive UI/runtime coverage. The Android tree contains 20,985 tracked paths, including vendor/native code. Full navigation and preference consumer tracing remains open. `docs/android_preferences_scan.csv` is a broad regex-discovery dump with false positives and is not authoritative. Dynamic preferences, remote flags, and proprietary implementation are not claimed covered.

## Additional screen and consumer checks

- `AyuGramPreferencesActivity` is registered from the account profile and from exteraGram's main preferences. Its row handlers persist the AyuConfig values directly. Ghost Mode expands four controls and updates the primary account's main-user-info notification. The scheduled-message and mark-read-after-send switches turn off the other option when both would be active.
- `AyuFilter` compiles user regexes with multiline matching and optional case-insensitivity, then caches results by dialog and message ID. Call sites include dialog previews, active chat rendering and `DownloadController`. Channel messages use the filter branch whenever filters are enabled, even if the `regexFiltersInChats` preference is off. The predicate matches message text without an observed sponsored-message exemption. This is a material safety and policy concern for any future filtering feature.
- `MessageSavingPreferencesActivity` stores the five media-scope toggles when its modal Save action is pressed. The parent screen also has separate deleted-message and history toggles. Media-scope, reactions, formatting, and TTL behavior remain in the full-port backlog until their hooks and closest iOS equivalents are traced.
- The settings debug rows can clear the Ayu database or delete `messages_v2` rows in the Telegram database. They are destructive maintenance actions and must not be copied into an ordinary user settings screen.
- `AyuForwarder` and its `SendMessagesHelper` call sites treat messages marked `ayuDeleted` or `ayuNoforwards` as copy-and-reupload candidates. The implementation downloads media and sends newly constructed text/document/photo messages through `AyuEasyUtils`; this can bypass Telegram's forward attribution and protected-content restriction. Any iOS reshare flow must respect Telegram's current `canCopy`/protected-content gates. This is a platform/security boundary, not a reason to omit ordinary allowed reshares or local history features.
- AyuSync exposes a user-provided endpoint and token plus a cleartext-capable connection toggle. The selected public AyuGram4A checkout does not include the backend implementation, and this pass found no backend repository reference to audit. Client protocol, authentication, synchronization payload, deletion/conflict behavior, and data minimization therefore remain unverified. Keep the iOS implementation disabled and do not send data until a backend/source endpoint and protocol documentation are available.

The forwarder finding was confirmed in AyuGram4A `7013145676d36d82ee13c02a89f72097b7490dcd`, in `AyuForwarder.java` and its call sites in `SendMessagesHelper.java`. These are source-level call-path findings. They do not constitute a runtime test of Android behavior.
## README-level feature coverage

The pinned Android `README.md` at `7013145676d36d82ee13c02a89f72097b7490dcd` describes 17 additional product features and scope claims. They are tracked as `README-A01` through `README-A17` in `ANDROID_FEATURES.csv`, separately from the 33 literal `AyuConfig` preferences. README entries are documentation claims and are not represented as code-verified implementation unless the ledger also records source evidence.

The README list includes secret-chat screenshots, no emulator detection, ad hiding, chats retained after ban/kick, TTL expiry controls, flexible Ghost Mode, message history, message filters, custom edited/deleted marks, local Premium, AyuSync, upstream-version tracking, Crashlytics opt-out, Monet theme, proprietary exteraGram exclusions, private history hooks, and localization/credits.

Account-scoped on-device regex filtering, an edited-message label, branded identity, About/provenance information, Ghost Mode controls, sponsored-entry hiding, and bounded text archives are implemented in the iOS overlay. They remain unverified on an iPhone, and the complete feature matrix is still in progress. TTL, media/reaction history, likely-offline profile indication, expanded localization, and remaining Android preferences require implementation or a documented iOS equivalent. Server premium status remains authoritative. AyuSync is blocked on a separate backend/protocol audit. No Crashlytics dependency will be added unless its existing configuration is proven and an opt-out can be implemented without adding telemetry. Native iOS appearance and broader settings localization remain in the port backlog.
