# Architecture

- Base repository: Telegram-iOS pinned at the SHA in `UPSTREAM_LOCK.json`.
- Android reference is read-only and separate.
- Keep Telegram engine, MTProto, session, and server semantics intact.
- Project-owned Swift additions live in `ios-overlay` and are applied only after verifying the exact pinned Telegram checkout. `tools/apply_ios_overlay.py` is called by iOS build workflows.
- The first implementation slice is a Foundation-only local message-filter model in the existing `SettingsModel` target. It explicitly exempts sponsored messages and does not change server state. Settings UI, account-scoped persistence and message-rendering integration remain outstanding.
- Account-scoped preferences and data must follow existing account isolation. Use Keychain and iOS data protection for secrets/files.
- No telemetry, third-party sync server, or Android implementation is added by this audit. API credentials are used only through protected GitHub Actions secrets for the Telegram app configuration.
- Do not persist or expose expired, deleted, protected, or otherwise unauthorized content.
- PortLab synthetic-only behavior stays disconnected from production networking.
