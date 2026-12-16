# CI and source checks

## Pinned toolchain

`ios-client/versions.json` at pinned Telegram-iOS SHA requests Xcode 27.1, Bazel 9.2.0 and macOS 27. GitHub's published `xcode-27` arm64 image lists Xcode 27.1 and macOS 27.0.1. Validate the exact installed toolchain and disk at job start. References: [GitHub runner Xcode 27 image](https://github.com/actions/runner-images/blob/main/images/macos/xcode-27-arm64-Readme.md), [GitHub Xcode 27 GA](https://github.blog/changelog/2026-10-15-xcode-27-runner-image-generally-available/).

## Build interface findings

Pinned `build-system/Make/Make.py` supports `--disableExtensions` for project generation. It supports `--disableProvisioningProfiles` but explicitly documents that it is for simulator and device builds fail. Device build requires one of the declared signing modes. Do not treat this as an AltStore bypass. `Make.py --help` attempted on Windows exited 1 with `ModuleNotFoundError: fcntl`, since this code imports Unix-only modules. Read its argparse sources until a macOS runner can execute the help command.

## Run status

No hosted runner was started. No GitHub Actions credentials or repository origin were available. Manual dispatch is required for macOS builds to avoid surprise runner spending. `xcodebuild` is absent locally.
