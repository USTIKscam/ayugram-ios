# AyuGram4A screen map

| Screen | Source | Confirmed controls | Status |
|---|---|---|---|
| AyuGram settings | `TMessagesProj/src/main/java/com/radolyn/ayugram/ui/preferences/AyuGramPreferencesActivity.java` | Ghost controls, read/online packet controls, scheduled messages, message saving/history toggles, local premium toggle, regex filters, configurable marks, drawer actions, WAL option | Code verified. Several features are excluded by terms/scope. |
| Message saving | `.../ui/preferences/MessageSavingPreferencesActivity.java` | Save media, formatting, reactions, bot messages, per-chat-type media controls | Code verified. Retention/save semantics need policy review. |
| Regex filters | `.../ui/preferences/RegexFiltersPreferencesActivity.java`, `RegexFilterEditActivity.java` | Enable, in chats, case sensitivity, filter CRUD/edit | Code verified. Need sponsored-message-safe design. |
| AyuSync | `.../ui/preferences/AyuSyncPreferencesActivity.java` | server URL/token, enable, TLS toggle, status/debug/event rows | UI verified. Backend/protocol not audited. Disabled in iOS. |
| exteraGram settings | `TMessagesProj/src/main/java/com/exteragram/messenger/preferences/*PreferencesActivity.java` | Separate fork settings, excluded from Ayu-specific parity ledger | Partial discovery only. |

Navigation registration and all runtime states are not yet exhaustively traced. Android assets and layout are reference-only and are not copied.
