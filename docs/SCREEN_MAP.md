# AyuGram4A screen map

| Screen | Source | Confirmed controls | Status |
|---|---|---|---|
| AyuGram settings | `TMessagesProj/src/main/java/com/radolyn/ayugram/ui/preferences/AyuGramPreferencesActivity.java` | Ghost controls, read/online packet controls, scheduled messages, message saving/history toggles, local premium toggle, regex filters, configurable marks, drawer actions, WAL option | Code verified. The iOS overlay currently exposes filters, edited label, scheduled sending, and online-status control. Full parity remains in progress. |
| Message saving | `.../ui/preferences/MessageSavingPreferencesActivity.java` | Save media, formatting, reactions, bot messages, per-chat-type media controls | Code verified. Retention/save semantics need policy review. |
| Regex filters | `.../ui/preferences/RegexFiltersPreferencesActivity.java`, `RegexFilterEditActivity.java` | Enable, in chats, case sensitivity, filter CRUD/edit | Code verified. Need sponsored-message-safe design. |
| AyuSync | `.../ui/preferences/AyuSyncPreferencesActivity.java` | server URL/token, enable, TLS toggle, status/debug/event rows | UI verified. Backend/protocol not audited. Disabled in iOS. |
| exteraGram settings | `TMessagesProj/src/main/java/com/exteragram/messenger/preferences/*PreferencesActivity.java` | Separate fork settings, excluded from Ayu-specific parity ledger | Partial discovery only. |

Navigation registration and all runtime states are not yet exhaustively traced. Android assets and layout are reference-only and are not copied.

## Verified interaction details

- The AyuGram screen expands the Ghost Mode row to expose four packet toggles. The scheduled-message and mark-read-after-send options are mutually exclusive in the UI and each resets the corresponding `AyuState` override when changed. The iOS port now has an account-scoped online-status switch wired to `AccountPresenceManager`, including a live settings-change notification. Read receipts, typing, upload progress, and offline-after-online behavior remain to be ported and verified.
- Regex filter settings have a split-row interaction. The switch toggles filtering, while the rest of the row opens filter settings. Filters are applied to dialog previews, chat messages and the media download controller. The `regexFiltersInChats` option gates normal chats, while channel messages take the filter path whenever filtering is enabled. Android does not exclude sponsored messages from its predicate. The iOS filter keeps sponsored messages visible and allows their automatic media prefetch to proceed.
- Message-saving media scope is edited in a modal with five chat/media categories and persisted only after pressing Save. This control can change local media downloads and requires explicit handling of protected, ephemeral and secret-chat content before porting.
- The debug section exposes actions that clear the Ayu database or delete message rows from the main local database. These are destructive diagnostics and are excluded from the iOS settings surface.
- AyuSync settings expose server URL and token fields, connection enablement, secure-connection toggle, force sync, profile navigation and diagnostic event/device/status fields. UI inspection does not establish server trust or protocol safety. Keep the feature disabled until its backend and data flows are audited.

## iOS parity follow-up

The iOS filter screen now offers a confirmation-backed clear-all action. It resets regex filtering and keeps the separate edited-message label. Android also checks regex matches in DownloadController.java at AyuGram4A SHA 7013145676d36d82ee13c02a89f72097b7490dcd, lines 616–621. The iOS overlay checks matching text in `InChatPrefetchManager.swift` before automatic prefetch. Sponsored messages remain visible in the current implementation; matching the Android source behavior still requires a focused parity review. Compile and device behavior remain unverified.
