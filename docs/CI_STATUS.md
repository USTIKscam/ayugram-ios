# CI and source checks

## Pinned toolchain and source

`UPSTREAM_LOCK.json` pins Telegram-iOS SHA `4334a025cfdfcbf10ed5d98d5f07914797e7c19f` and AyuGram4A SHA `7013145676d36d82ee13c02a89f72097b7490dcd`. Rechecked with `git ls-remote` on 2026-12-19, both still match their upstream default/source branches (`master` and `rewrite`, respectively). The iOS source requests Xcode 27.1, Bazel 9.2.0 and macOS 27. Standard public GitHub-hosted `xcode-27` is used. See [GitHub runner image](https://github.com/actions/runner-images/blob/main/images/macos/xcode-27-arm64-Readme.md).

## Current run status — 2026-12-19

- Simulator run [`50476042245`](https://github.com/USTIKscam/ayugram-ios/actions/runs/50476042245), source commit `322ec3b`, completed with failure after 5,643 seconds. Checkout, runner preflight, pinned source fetch, overlay and configuration succeeded. Bazel reached 14,000/14,792 actions, then failed compiling `ChatEntityKeyboardInputNode.swift:2838`: `Self.hasPremium` resolved to a type without that static member in the gesture-recognizer closure. The dav1d sandbox `.git` warning was not the failure.
- Fix replaces helper calls with the declaring type `ChatEntityKeyboardInputNode.hasPremium`; local overlay and 157 Python tests pass. Simulator run [`50485374470`](https://github.com/USTIKscam/ayugram-ios/actions/runs/50485374470) is in progress on commit `c9e02bb` with the standard public `xcode-27` runner. Runner preflight, pinned-source fetch, overlay and configuration/provisioning setup passed; Bazel simulator compilation is running. Swift model workflow [`50485975958`](https://github.com/USTIKscam/ayugram-ios/actions/runs/50485975958) passed on `371f471`, including the self-avatar gate. Full Telegram app Bazel run `50485374470` still compiles `c9e02bb`, so it does not include that newer UI change. No successful full-app compile or package artifact yet.
- Stale queued run `50481630714` was canceled before receiving a runner. The active workflow remains Simulator-only for baseline verification.
- The active workflow is simulator-only. No current device IPA build or AltStore install check has passed. An earlier user-reported IPA launch showed ordinary Telegram and is not evidence that the AyuGram overlay build was installed.

## Latest source update — 2026-12-19

- Account-local Premium was extended to the owner's profile and self-authored-message video-avatar gates through the shared `AccountContext` helper. Patcher migration and regression tests pass. The latest source commit `a9ceca1` extends both the self-profile header and own-message avatar gates. `159` Python tests, Android audit `33/33`, overlay reapplication, Python compilation and diff check pass. Simulator run [`50487975590`](https://github.com/USTIKscam/ayugram-ios/actions/runs/50487975590) is queued for a public macOS runner. Earlier run `50485374470` still compiles `c9e02bb` and does not include these updates. The latest REST job-log shows 8,819/14,792 Bazel actions in upstream tgcalls/WebRTC and Lean bindings. No compile errors are present in the log so far; AyuGram-specific targets remain ahead. The job is still active; no new Bazel log lines appeared for about 31 minutes after `SyncCoreExport` began, so this is a long-running upstream compile rather than a reported failure.
## Build and artifact handling

Simulator workflow verifies its temporary arm64 Simulator package and deletes it without upload. Device workflows include an owner-signing option and a local AltStore profile preparation option. Device artifacts are encrypted for a workstation-only RSA public key before upload; the private key stays outside the repository. Neither device workflow has yet produced a currently verified IPA from the latest port.

## Historical notes

Earlier runs reached Bazel but failed or were canceled before package verification. These records are historical and superseded by the current run status above. The successful Swift model tests and source audit do not substitute for compiling the full Telegram application target.
