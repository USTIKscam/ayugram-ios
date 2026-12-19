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

The pinned Android `README.md` at `7013145676d36d82ee13c02a89f72097b7490dcd` describes product features and scope claims, tracked separately from the 33 literal `AyuConfig` preferences. The master-spec IDs are `README-A01` through `README-A17`; localization and credits are tracked as `README-Localization`. `README-A01` is owner-controlled API credentials, evidenced by `BuildVars.APP_ID` and `APP_HASH` sourced from `BuildConfig` at lines 44–48. README entries remain documentation claims unless the ledger also records source evidence.

## Master prompt ID correction — 2026-12-19

The first matrix version numbered the README claims starting with secret-chat screenshots and omitted the API-credential requirement. The matrix now follows the master prompt: A01 owner-controlled Telegram credentials, A02 screenshots, A03 emulator detection, A04 sponsored ads, A05 retained chats, A06 TTL expiry, A07 Ghost Mode, A08 history, A09 filters, A10 marks, A11 local Premium, A12 AyuSync, A13 upstream tracking, A14 crash reporting, A15 Monet, A16 proprietary exteraGram exclusions, and A17 private history hooks. Localization/credits have a separate ID. Earlier dated `PROGRESS.md` and `BLOCKERS.md` entries may use the former numbering; the current matrix is authoritative.

The master-aligned README list includes owner-controlled API credentials, secret-chat screenshots, no emulator detection, ad hiding, chats retained after ban/kick, TTL expiry controls, flexible Ghost Mode, message history, message filters, custom edited/deleted marks, local Premium, AyuSync, upstream-version tracking, Crashlytics opt-out, Monet theme, proprietary exteraGram exclusions, and private history hooks. Localization/credits are tracked separately.

Account-scoped on-device regex filtering, an edited-message label, branded identity, About/provenance information, Ghost Mode controls, sponsored-entry hiding, and bounded text archives are implemented in the iOS overlay. They remain unverified on an iPhone, and the complete feature matrix is still in progress. TTL, media/reaction history, likely-offline profile indication, expanded localization, and remaining Android preferences require implementation or a documented iOS equivalent. Server premium status remains authoritative. AyuSync is blocked on a separate backend/protocol audit. No Crashlytics dependency will be added unless its existing configuration is proven and an opt-out can be implemented without adding telemetry. Native iOS appearance and broader settings localization remain in the port backlog.

## Correction: chats retained after ban/kick

The earlier README-A04 entry saying that no runtime implementation existed in the AyuGram Android reference was incomplete. A follow-up audit of the separately credited Telegraher source at `graher_12.92.1` (`0f8f9e78480147d98191179907fe89ed727e56d3`, verified with `git ls-remote`) found the implementation pattern. `ChatObject.java` globally changes membership predicates, while `MessagesController.deleteDialog` suppresses ordinary dialog deletion. This keeps chats broadly visible, but it does not expose a narrowly scoped local archive policy and may alter normal leave/kick semantics. It will not be copied wholesale.

On the pinned Telegram-iOS source, `UpdatePeers.swift` excludes non-member/kicked peers from normal chat-list inclusion. `ChatControllerContentData.swift` dismisses the active screen when channel participation changes to kicked. A dedicated iOS implementation remains unbuilt. The membership-update path in `UpdatePeers.swift` only changes chat-list inclusion for kicked channels and does not clear message history. By contrast, the explicit `removePeerChat` path clears history for cloud groups, while its cloud-channel path only removes list inclusion. An archive must therefore capture kicked cloud peers at the membership transition and remain separate from manual delete/leave flows. It must not restore server access, fetch inaccessible history, or retain Secret Chat, TTL, protected, or otherwise ephemeral content. Add a user-visible deletion/retention control before calling this port complete.

## Correction: media-saving preferences and private history hook

The public AyuGram4A tree does contain runtime call sites for media archival. `AyuMessagesController.onMessageEditedInner` invokes `AyuMessageUtils.mapMedia(prefs, revision, !sameMedia)`, and its deleted-message path invokes `mapMedia(prefs, deletedMessage, true)`. `AyuMessageHistory` later maps archived revisions back into Telegram message objects. The five media-scope settings are stored by `MessageSavingPreferencesActivity` and loaded by `AyuConfig`.

The `AyuMessageUtils` implementation is imported from `com.radolyn.ayugram.proprietary`, which is excluded from the checkout. Therefore media mapping, scope enforcement, file-copy details, protected-content behavior, and cleanup policy cannot be verified from the public source. The earlier ledger text claiming no runtime consumer was incorrect. `ANDROID_FEATURES.csv` now records the public call path and the unavailable helper boundary. The first iOS media-archive adaptation is now implemented as described below; exact Android helper parity remains unverified pending an auditable behavior contract.

## iOS media archive implementation progress

The iOS overlay now copies only complete resources already present in MediaBox for an eligible edited/deleted ordinary cloud message. Photo representations and documents are bounded to eight resources per message and 20 MiB per file, stored in the account's Application Support directory with iOS file protection and excluded from device backups, and exposed from the history viewer through the system share sheet. Cleanup removes media older than 30 days and enforces a 100 MiB account-folder budget. Settings include the Android-compatible global media switch and five chat-scope defaults. The capture path rejects copy-protected and TTL/ephemeral messages and does not request remote fetching.

This is an independent iOS adaptation. Android's `AyuMessageUtils.mapMedia` remains proprietary and unavailable, so format parity is unverified. Swift/Bazel compilation and iPhone runtime behavior are still required. The initial implementation also archives only media accompanying captured edits/deletions, not a general media export feature.

## Additional Android call path: re-sending archived deleted messages

A source sweep beyond the README found `AyuForwarder`, called from Android `SendMessagesHelper`. It downloads/re-uploads media for messages marked Ayu-deleted or no-forwards and batches eligible messages, with album grouping. The iOS adaptation now shares text plus already-cached attachments from its local deleted-message viewer through the system share sheet. It remains scoped to content already captured under the archive's ordinary-cloud, non-copy-protected, non-TTL guards. It does not reproduce reply routing, album grouping, or a no-forwards bypass. Runtime and share-extension behavior remain unverified on iPhone.

## Additional Android call path: explicit local archive before deletion

`AlertsCreator` adds the `DeleteKeepLocally` choice to Android's delete confirmation and calls `AyuMessagesController.onMessageDeleted` before removing selected records. The iOS adaptation adds a context-menu action for eligible ordinary cloud messages. It writes the archive record and already-cached attachments through the same bounded archive implementation, after which the normal delete action remains available. This is an archive-first menu action rather than an inline deletion checkbox. Secret, TTL, ephemeral, and copy-protected content remains excluded. Swift/Bazel and device interaction are not yet verified.

## Additional local Premium call sites

Android `AyuConfig.localPremium` is applied through `MessagesController.isPremiumUser` and user-limit helpers rather than changing the Telegram account entitlement. iOS now also routes the pinned Telegram attachment menu's Premium quick-reply insertion, todo creation and editing UI, and premium-emoji preservation branch through its account-local AyuGram flag. These changes expose client controls only; Telegram RPC authorization and server-side Premium requirements are unchanged. Static source integration is covered, while full Bazel compilation and Telegram-server/device behavior remain unverified.

The local Premium presentation audit additionally covered Telegram-iOS chat rich-text composition, StickerPickerScreen link action/icon, and personal profile-note URL/entity parsing. The Android hook sets local Premium through the same account user model but does not grant Telegram server entitlement. The iOS local flag therefore affects these presentation/serialization controls only; Secret Chat rich-text limitations remain intact. These source integrations have patcher tests but require Bazel and device checks.

Further account-local Premium UI parity now includes wallpaper set-for-both, theme accent controls, the collectible-gift wear action, todo check/uncheck actions, profile copy-protection entry points, and account name-color settings. These features may still be rejected by Telegram servers when the account lacks actual Premium or required peer permissions. Python integration tests prove source transformations and idempotency, not RPC acceptance or runtime UI.

The remaining audited local-Premium presentation surfaces in this pass include formatted-message forwarding without sender names, QR theme resolution and emoji selection, the viewer-account Story stealth/HD/download controls, AdsInfo removal actions, message action limit calculation, profile Settings rows, and similar-channel expansion. Account-local value is combined with server Premium where the UI is reactive and scoped to the current account where peers are compared. Secret Chat rich-text limitations remain. All premium actions continue through the existing Telegram APIs, which may reject the operation without server entitlement or peer permissions.
