# GitHub repository setup

The public repository is [`USTIKscam/ayugram-ios`](https://github.com/USTIKscam/ayugram-ios), default branch `main`. The local remote is configured and commits are pushed through Git Credential Manager. Follow `PROGRESS.md` for the latest commit and build references.

The repository intentionally excludes local upstream checkouts, generated API build configuration, signing certificates, provisioning profiles, private encryption keys, and IPA files. Workflows fetch immutable revisions from `UPSTREAM_LOCK.json`. Required Telegram API credentials are stored as GitHub Actions secrets and are never written to tracked source files. Do not copy secret values into issues, logs, or this document.

The GitHub repository connector used for review is read-only. Workflow dispatch and status polling are performed using the locally authorized Git Credential Manager session. Only standard public GitHub-hosted runners are used. No paid larger runner or external build service is configured.
