## 2026-12-16 — Phase 0 / baseline gate

- Workspace began empty, not a Git repository. Upstream repositories cloned into `ios-client/` and `android-reference/`.
- Pinned Telegram-iOS SHA: `4334a025cfdfcbf10ed5d98d5f07914797e7c19f` (`master`, commit date 2026-11-30). Android AyuGram4A rewrite SHA: `7013145676d36d82ee13c02a89f72097b7490dcd` (commit date 2023-07-28).
- Telegram checkout initially hit Windows MAX_PATH, exit 128. Retried checkout with `core.longpaths=true`, exit 0. Recursive submodule status captured in `UPSTREAM_SUBMODULES.json`.
- Android tree has 20,985 tracked paths. All 53 AyuGram Java files listed. `tools/audit_android.py` passed exit 0, validating 33 literal preference keys/defaults/source lines against the pinned source ledger.
- Proprietary AyuGram submodule deliberately excluded. Public `AyuMessageUtils` call sites are recorded as SOURCE_GAP.
- Tool checks: `git --version` exit 0 (2.56.0.windows.4), `python --version` exit 0 (3.12.10), `xcodebuild` unavailable, WSL reports no installed distribution. `Make.py --help` exit 1 (`ModuleNotFoundError: fcntl`). No GitHub CLI or credential environment variables found.
- Current upstream toolchain from `versions.json`: app 13.5, Xcode 27.1, Bazel 9.2.0, macOS 27. Runner image compatibility confirmed from GitHub source. No Actions runner was started.
- `Make.py` source confirms The upstream Make.py build parser has no supported `--disableExtensions` option; `--disableProvisioningProfiles` is simulator-only. No valid device signing path or IPA was verified.
- No app code changes. Initial baseline has not passed because no macOS job ran. No API credentials, signing identity, or device access supplied.

### Next work

1. Continue activity navigation and all preference consumer tracing, and generate full third-party license manifest.
2. Obtain authorized macOS Actions access or compatible Mac access, then run upstream baseline before altering app code.
3. Device spike requires owner's own API credentials and signing method stored securely. Owner performs any AltStore installation and login.
## 2026-12-16 — CI audit artifact

- Added `.github/workflows/audit.yml`, read-only permissions, pinned checkout action, pinned Android SHA fetch, timeout, concurrency, and source-ledger validator.
- Workflow has not run. The root project Git repository is now initialized locally. No remote or Actions run exists.
## 2026-12-16 — CI implementation checkpoint

- Re-ran `git ls-remote` for both required branches. Telegram-iOS `master` HEAD and AyuGram4A `rewrite` HEAD still match the pinned SHAs. No stale alternative commit was selected.
- Checked out upstream commit dates: Telegram-iOS HEAD 2026-11-30; AyuGram4A rewrite HEAD 2023-07-28. The latter is old but remains the current ref head.
- Confirmed GitHub `xcode-27` runner image supports Xcode 27.1, arm64, 3 M1 cores, 7 GB RAM and 14 GB SSD. Confirmed upstream Bazel `9.2.0-darwin-arm64` release asset responds HTTP 200 (60,465,184 bytes). Upstream Make.py validates downloaded binary SHA-256 from versions.json.
- Added manual-only workflows for source audit, simulator baseline, and device arm64 IPA. Build workflows check Xcode version and report SDK, architecture and free disk. No job has been dispatched.
- Actions pinned to checked tag commits: checkout v6.0.0, upload-artifact v5.0.0. API and signing secrets are scoped to only required steps. Signing materials are ephemeral and excluded from artifacts.
- Added build configuration generator with validation. Test with dummy credentials generated valid JSON and exited 0. Missing-credential path exited 2 without writing a config. Workflow YAML parsed successfully.
- Cost review: private standard macOS runner draws from included Actions compute and is billable after allowance. No runner was started. `gh` CLI absent and no Git repository/authenticated GitHub session existed, so private repo creation, push and log retrieval remain unavailable.
- Local root repository setup underway. Application code remains unchanged pending the upstream baseline build gate.
## 2026-12-16 — GitHub access check

- The connected GitHub connector identifies an authenticated user, but repository enumeration returned an empty list. The connector exposes repository file/PR operations, not repository creation or workflow dispatch.
- `gh` is not installed. Local root Git repository is initialized on `main`, and project files are staged. No commit was created because no author identity is configured. No GitHub remote exists.
- The browser is not being used for authentication or to create a repository. No public repo, release, or workflow run was created.
## 2026-12-16 — Final local verification

- Root Git repository initialized on branch `main`; 28 project files staged. Upstream source clones are ignored. No commit was made because author identity is unset. No remote configured.
- Final checks: Android ledger validator exit 0; lock JSON parser exit 0; all three workflow YAML files parse; build-config generator passed dummy-value smoke test and missing-values rejection; `git diff --cached --check` exit 0.
- `git ls-remote` confirms both refs still match pinned SHAs. Bazel release asset HEAD response is HTTP 200. Xcode runner image available.
- Private GitHub repository creation, workflow dispatch and build-log analysis remain blocked by missing `gh`, empty accessible repository list and absent create/dispatch operations in the connected API. No paid macOS job was launched.
- No Simulator/device build, app test, commit, push or IPA yet.
