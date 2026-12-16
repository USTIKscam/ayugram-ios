# Source audit status

Pinned source SHA is in `../UPSTREAM_LOCK.json`.

## Code-verified AyuConfig preferences

`AyuConfig.java` declares preference reads. `docs/ANDROID_FEATURES.csv` enumerates discovered keys and records their source activities. These are code findings only. Runtime defaults and observed behavior remain unverified.

Key declarations are in `TMessagesProj/src/main/java/com/radolyn/ayugram/AyuConfig.java` lines 69–224. Main screen behavior is in `ui/preferences/AyuGramPreferencesActivity.java`, saving options in `ui/preferences/MessageSavingPreferencesActivity.java`, filters in `ui/preferences/RegexFiltersPreferencesActivity.java`, and sync in `ui/preferences/AyuSyncPreferencesActivity.java`.

## Known risk classifications

- Presence/read/upload status controls: TERMS_LIMIT, no iOS implementation planned.
- Deleted-message and history retention: TERMS_LIMIT for other users' removed/ephemeral content, OUT_OF_SCOPE for retention behavior.
- Sponsored-message suppression: TERMS_LIMIT, do not implement.
- Local premium entitlement: OUT_OF_SCOPE as entitlement spoofing.
- AyuSync: SOURCE_GAP pending a separate backend protocol audit. No endpoint or token is enabled in the iOS app.
- Regex filters: candidate for local filtering only after verifying they do not suppress official sponsored messages or alter server behavior.
- UI assets: do not copy; rebuild with native iOS components and independently licensed assets.

## Coverage limitations

This is an initial source-ledger, not exhaustive UI/runtime coverage. The Android tree contains 20,985 tracked paths, including vendor/native code. Full navigation and preference consumer tracing remains open. `docs/android_preferences_scan.csv` is a broad regex-discovery dump with false positives and is not authoritative. Dynamic preferences, remote flags, and proprietary implementation are not claimed covered.
