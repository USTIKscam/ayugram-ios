# CI and source checks

## Pinned toolchain

`ios-client/versions.json` at pinned Telegram-iOS SHA requests Xcode 27.1, Bazel 9.2.0 and macOS 27. GitHub's published `xcode-27` arm64 image lists Xcode 27.1 and macOS 27.0.1. Validate the exact installed toolchain and disk at job start. References: [GitHub runner Xcode 27 image](https://github.com/actions/runner-images/blob/main/images/macos/xcode-27-arm64-Readme.md), [GitHub Xcode 27 GA](https://github.blog/changelog/2026-10-15-xcode-27-runner-image-generally-available/).

## Build interface findings

Pinned `build-system/Make/Make.py` supports `--disableExtensions` for project generation. It supports `--disableProvisioningProfiles` but explicitly documents that it is for simulator and device builds fail. Device build requires one of the declared signing modes. Do not treat this as an AltStore bypass. `Make.py --help` attempted on Windows exited 1 with `ModuleNotFoundError: fcntl`, since this code imports Unix-only modules. Read its argparse sources until a macOS runner can execute the help command.

## Run status

Run `49788732606` reached a live Bazel progress mark of `8,349 / 14,793` actions, then was cancelled before package verification or upload. This was a security stop, not a build failure. GitHub's log archive lagged the live feed. No artifact was uploaded.

The public repository's simulator workflow now verifies the IPA on the hosted runner, then deletes the temporary package without uploading it. Device workflow output is encrypted to a workstation-only RSA public key before artifact upload. The private key is stored under the local user's `%LOCALAPPDATA%\AyuGram` directory and is not in GitHub or the repository. `tools/decrypt_ipa_artifact.py` verifies both ciphertext and plaintext SHA-256 values before writing an IPA.

The source audit workflow passed at run `49756053630`. Simulator runs `49804533307` and `49807503265` both expired/cancelled after approximately 45 minutes queued without a hosted runner. For run `49807503265`, the GitHub API returns a cancelled `build` job with no steps, no logs URL, and an empty artifact list. The job never reached preflight, so this is a runner availability blocker rather than a source/build failure. Do not select paid runner options without the owner's approval. No local Xcode is installed. No simulator IPA is published. A device IPA has not been built or tested in AltStore yet.
