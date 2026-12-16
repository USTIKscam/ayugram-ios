# Architecture

- Base repository: Telegram-iOS pinned at the SHA in `UPSTREAM_LOCK.json`.
- Android reference is read-only and separate.
- Keep Telegram engine, MTProto, session, and server semantics intact.
- Future additions should use existing public preference/storage/UI patterns after BUILD dependency analysis. Proposed Port* module names in the master spec are placeholders only.
- Account-scoped preferences and data must follow existing account isolation. Use Keychain and iOS data protection for secrets/files.
- No telemetry, third-party sync server, API credential, or Android implementation is added by this audit.
- Do not persist or expose expired, deleted, protected, or otherwise unauthorized content.
- PortLab synthetic-only behavior stays disconnected from production networking.

No production code changes have been made yet. Baseline build gate comes first.
