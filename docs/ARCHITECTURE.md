# Architecture

- Base repository: Telegram-iOS pinned at the SHA in `UPSTREAM_LOCK.json`.
- Android reference is read-only and separate.
- Keep Telegram engine, MTProto, session, and server semantics intact.
- Project-owned Swift additions live in `ios-overlay` and are applied only after verifying the exact pinned Telegram checkout. `tools/apply_ios_overlay.py` is called by iOS build workflows.
- Current iOS implementation includes a Foundation-only account-scoped regex filter model in the existing `SettingsModel` target, a settings screen, local chat-list preview and open-chat filtering, edited-message labels, About metadata, and a sponsored-message-safe in-chat auto-prefetch hook. It does not change Telegram server state. Swift model tests pass on the pinned macOS runner. Full app compilation and device behavior for the latest overlay still require verification.
- Account-scoped preferences and data must follow existing account isolation. Use Keychain and iOS data protection for secrets/files.
- No telemetry, third-party sync server, or Android implementation is added by this audit. API credentials are used only through protected GitHub Actions secrets for the Telegram app configuration.
- Do not persist or expose expired, deleted, protected, or otherwise unauthorized content.
- PortLab synthetic-only behavior stays disconnected from production networking.
