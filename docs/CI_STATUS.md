# CI and source checks

## Pinned toolchain and source

`UPSTREAM_LOCK.json` pins Telegram-iOS SHA `4334a025cfdfcbf10ed5d98d5f07914797e7c19f` and AyuGram4A SHA `7013145676d36d82ee13c02a89f72097b7490dcd`. Rechecked with `git ls-remote` on 2026-12-19, both still match their upstream default/source branches (`master` and `rewrite`, respectively). The iOS source requests Xcode 27.1, Bazel 9.2.0 and macOS 27. Standard public GitHub-hosted `xcode-27` is used. See [GitHub runner image](https://github.com/actions/runner-images/blob/main/images/macos/xcode-27-arm64-Readme.md).

## Current run status — 2026-12-19

- Fix replaces helper calls with the declaring type `ChatEntityKeyboardInputNode.hasPremium`; local overlay and 157 Python tests pass. The old Simulator run [`50485374470`](https://github.com/USTIKscam/ayugram-ios/actions/runs/50485374470) on `c9e02bb` was canceled after its archived log stopped progressing for an extended period. Current Simulator run [`50487975590`](https://github.com/USTIKscam/ayugram-ios/actions/runs/50487975590) uses the newer code commit `a9ceca1` on the standard public `xcode-27` runner. Runner preflight, pinned-source fetch, overlay, configuration and simulator provisioning setup passed; the job is in `Build simulator baseline`. GitHub's job-log endpoint currently returns 404 while the step is running. Swift model workflow [`50485975958`](https://github.com/USTIKscam/ayugram-ios/actions/runs/50485975958) passed on `371f471`. No successful full-app compile or package artifact yet.
- Stale queued run `50481630714` was canceled before receiving a runner. The active workflow remains Simulator-only for baseline verification.
- The active workflow is simulator-only. No current device IPA build or AltStore install check has passed. An earlier user-reported IPA launch showed ordinary Telegram and is not evidence that the AyuGram overlay build was installed.

## Latest source update — 2026-12-19

- Account-local Premium was extended to the owner's profile and self-authored-message video-avatar gates through the shared `AccountContext` helper. Patcher migration and regression tests pass. Source commit `a9ceca1` contains both the self-profile header and own-message avatar gates. `159` Python tests and Android audit `33/33` passed before the current run. Simulator run [`50487975590`](https://github.com/USTIKscam/ayugram-ios/actions/runs/50487975590) passed setup and is actively compiling. The previous stalled run was canceled. Current compile logs are not yet available through GitHub's log API, so no Bazel progress count or compiler result can be claimed.
- A source audit found the V2 chat-list search remove-ad action still checked only Telegram's server Premium. The overlay now also recognizes the account-local setting while keeping Telegram's existing action. Added source/idempotency test and BUILD import; local suite passes `160`, Android audit passes `33/33` settings and `53` ledger rows. This change is newer than the in-progress run `50487975590`; a fresh Simulator workflow will be dispatched after commit. No full compile or artifact result yet.
- Code commit `080e1f3` and latest source commit `f167f04` are pushed. Stale Simulator run [`50496948170`](https://github.com/USTIKscam/ayugram-ios/actions/runs/50496948170) was canceled while pending. Current latest run [`50497333317`](https://github.com/USTIKscam/ayugram-ios/actions/runs/50497333317) is queued for `f167f04`; active run [`50487975590`](https://github.com/USTIKscam/ayugram-ios/actions/runs/50487975590) still builds older `a9ceca1`. Latest code includes account-local Premium in V2 search ad removal, Story editor caption-limit/link/timeout gates, and GiftViewScreen owned-gift wear presentation. Python source/idempotency checks and local audit pass (`160` tests, `33/33` settings, `53` ledger rows). Channel-gift boost-level authorization remains unchanged. No successful full-app compile/package is confirmed.
## Build and artifact handling

Simulator workflow verifies its temporary arm64 Simulator package and deletes it without upload. Device workflows include an owner-signing option and a local AltStore profile preparation option. Device artifacts are encrypted for a workstation-only RSA public key before upload; the private key stays outside the repository. Neither device workflow has yet produced a currently verified IPA from the latest port.

## Historical notes

Earlier runs reached Bazel but failed or were canceled before package verification. These records are historical and superseded by the current run status above. The successful Swift model tests and source audit do not substitute for compiling the full Telegram application target.
