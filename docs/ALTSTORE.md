# AltStore status and tested path

The supported high-level flow is a device `release_arm64` IPA created by Telegram's pinned `Make.py build`, verified as an iOS arm64 app, then imported by the owner through AltStore Classic/AltServer. AltStore Classic sideloads non-notarized IPAs and performs device signing. The IPA builder still needs a valid upstream signing configuration because Telegram's `--disableProvisioningProfiles` option is documented by Make.py as simulator-only, with device builds failing. Do not use fake-codesigning profiles or set that flag for device targets.

The device workflow expects owner-controlled P12 and provisioning profiles encrypted at rest as GitHub Actions secrets. P12 must be passwordless for the pinned upstream `ImportCertificates.py` flow. The archive is created outside the workspace and deleted after extraction. CI never receives Apple ID login credentials or Telegram login codes.

No IPA exists yet. The workflow has not run. `DEVICE_INSTALL_UNVERIFIED` remains the applicable status until the owner installs it on the target iPhone. The minimum iOS version must be checked against the actual device before installation.
