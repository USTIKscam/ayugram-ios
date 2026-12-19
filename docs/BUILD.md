# Build workflows and signing input

Both macOS builds are `workflow_dispatch` only. The runner is the standard `xcode-27` arm64 image, pinned to Xcode 27.1 by preflight. It has 3 M1 cores, 7 GB RAM and 14 GB SSD. The job reports real free disk, SDK and architecture before fetching source. Bazel is downloaded by the pinned upstream Make.py and its SHA-256 is validated against `versions.json`.

The repository is public. GitHub documents standard hosted runners, including `xcode-27`, as free for public repositories. Earlier simulator jobs sometimes ended without runner assignment. Current run `50476042245` reached the pinned Xcode 27.1 image and is still compiling Bazel. The project uses only standard public runners and no paid third-party service.

## Simulator workflow

Requires repository secrets `TG_API_ID`, `TG_API_HASH` and repository variables `APP_BUNDLE_ID`, `APP_URL_SCHEME`. It builds only `release_sim_arm64`, verifies the Simulator arm64 product, then deletes the temporary IPA. Simulator artifacts are not uploaded and cannot be sideloaded to an iPhone.

## Device IPA workflow

In addition to API credentials and app variables, requires `APPLE_TEAM_ID` and a protected `SIGNING_BUNDLE_BASE64` secret. The secret must be a Base64-encoded ZIP with `certs/` containing an owner-controlled unencrypted `.p12` and `profiles/` containing valid `.mobileprovision` files for the exact app and all embedded extension bundle IDs. The main app profile must carry the entitlement required by the pinned build. These certificates and profiles must belong to the owner. The workflow imports the certificate into an ephemeral runner keychain, produces a signed arm64 IPA, checks its signature and records a checksum.

The upstream `build` command does not expose `--disableExtensions`. The owner-signed workflow uses the upstream device build interface and requires matching profiles for the app and embedded extensions.

## Local AltStore signing workflow

`ios-altstore-device.yml` prepares temporary profiles by retargeting the pinned upstream fake-codesigning profiles and signing them with the public fake certificate bundled by Telegram. It does not need the owner's Apple Team ID, P12, or provisioning profiles. The resulting device IPA is not Apple-signed for installation. Before upload it is encrypted for the workstation-only RSA key. AltStore Classic on the owner's PC must re-sign it using the owner's Apple account. The profile transformation has local unit tests, but its CMS signing step and the complete device build still require verification on `xcode-27`.

AltStore Classic can sideload non-notarized IPAs through AltServer. This path remains unverified until a real device import succeeds. Extension profiles, App Groups, Personal Team entitlements, and App ID quotas may require changes based on actual import results.
