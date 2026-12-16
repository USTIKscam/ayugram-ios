# Build workflows and signing input

Both macOS builds are `workflow_dispatch` only. The runner is the standard `xcode-27` arm64 image, pinned to Xcode 27.1 by preflight. It has 3 M1 cores, 7 GB RAM and 14 GB SSD. The job reports real free disk, SDK and architecture before fetching source. Bazel is downloaded by the pinned upstream Make.py and its SHA-256 is validated against `versions.json`.

The repository is public. Simulator run `49757160194` failed because the simulator provisioning-profile flag was not passed. Retry `49758792841` failed when Swift received parallelism flags as source inputs. Run `49788732606` on the verified `xcode-27` runner is currently compiling the graph after successful analysis. The device workflow has not been dispatched. GitHub-hosted macOS compute is metered and may consume included allowance or incur charges. The project owner approved use of Actions for this baseline work. No paid third-party runner or service is configured.

## Simulator workflow

Requires repository secrets `TG_API_ID`, `TG_API_HASH` and repository variables `APP_BUNDLE_ID`, `APP_URL_SCHEME`. It builds only `release_sim_arm64`, verifies the Simulator arm64 product and uploads a short-retention simulator artifact. This artifact cannot be sideloaded to an iPhone.

## Device IPA workflow

In addition to API credentials and app variables, requires `APPLE_TEAM_ID` and a protected `SIGNING_BUNDLE_BASE64` secret. The secret must be a Base64-encoded ZIP with `certs/` containing an owner-controlled unencrypted `.p12` and `profiles/` containing valid `.mobileprovision` files for the exact app and all embedded extension bundle IDs. The main app profile must carry the entitlement required by the pinned build. These certificates and profiles must belong to the owner. The workflow imports the certificate into an ephemeral runner keychain, produces a signed arm64 IPA, checks its signature and records a checksum.

The upstream `build` command does not expose `--disableExtensions`. The workflow therefore does not promise a minimal-extension IPA. It uses the official device build interface and requires matching valid profiles for the selected application and any bundled extensions. We found a lower-level BUILD flag, but `Make.py` does not apply or expose it for a device build, so it is not used as a shortcut.

AltStore Classic can sideload non-notarized IPAs through AltServer. The build remains unverified for AltStore until a real device import succeeds. The user wants an IPA for personal use on their phone. Investigate whether the pinned upstream build can produce an IPA that AltStore can sign without an owner P12 before requesting signing assets. The signing configuration and extension entitlements may need adjustment based on the first actual build and the owner's Apple account capabilities.
