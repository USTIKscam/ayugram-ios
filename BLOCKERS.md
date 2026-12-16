# Blockers

- **GitHub repository/dispatch**: a connected GitHub identity was verified, but its accessible repo list is empty and the connector lacks repository creation and workflow-dispatch operations. `gh` is absent, and no remote exists. Local project files are staged on `main`.
- **Runner compute spending**: `xcode-27` matches Xcode 27.1 and is available, but a private macOS job draws from included Actions compute and is billable beyond the allowance. No job was dispatched.
- **Telegram application credentials**: configure owner-issued `TG_API_ID` (numeric) and `TG_API_HASH` (32 hex characters) as private repository Actions secrets. Set owner-controlled `APP_BUNDLE_ID` and unique `APP_URL_SCHEME` repository variables. Do not put these in commits or chat.
- **Device IPA signing**: provide the owner's `APPLE_TEAM_ID` and valid development signing certificate/provisioning profiles for the main app and all bundled extensions in `SIGNING_BUNDLE_BASE64`. The P12 must be passwordless for the pinned upstream importer. Do not use fake profiles. Device workflow is prepared but unrun.
- **AltStore/device acceptance**: actual target iPhone iOS version is unknown; import and launch must be owner-tested.
- **Source parity**: AyuConfig ledger checks all 33 literal preference declarations, while full Android navigation/runtime trace and complete third-party license inventory remain open. Proprietary submodule remains excluded.
