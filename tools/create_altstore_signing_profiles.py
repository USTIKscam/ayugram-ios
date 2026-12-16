#!/usr/bin/env python3
"""Create temporary, self-signed iOS profiles for a later local AltStore re-sign."""

import argparse
import base64
import datetime as dt
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path


PROFILE_SUFFIXES = {
    "Telegram.mobileprovision": "",
    "Share.mobileprovision": ".Share",
    "NotificationService.mobileprovision": ".NotificationService",
    "NotificationContent.mobileprovision": ".NotificationContent",
    "Widget.mobileprovision": ".Widget",
    "Intents.mobileprovision": ".SiriIntents",
    "BroadcastUpload.mobileprovision": ".BroadcastUpload",
    "WatchApp.mobileprovision": ".watchkitapp",
    "WatchExtension.mobileprovision": ".watchkitapp.watchkitextension",
    "WidgetRuntime.mobileprovision": ".WidgetRuntime",
}


def rewrite_profile(profile, *, bundle_id, team_id, suffix, certificate_der, now=None):
    """Retarget an upstream fake profile; Apple/AltStore will replace it before install."""
    if now is None:
        now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None, microsecond=0)
    result = dict(profile)
    entitlements = dict(result.get("Entitlements", {}))
    target_bundle_id = bundle_id + suffix
    target_app_id = team_id + "." + target_bundle_id

    result["ApplicationIdentifierPrefix"] = [team_id]
    result["TeamIdentifier"] = [team_id]
    result["CreationDate"] = now
    result["ExpirationDate"] = now + dt.timedelta(days=3650)
    result["TimeToLive"] = 3650
    result["UUID"] = str(uuid.uuid4())
    result["Name"] = "AyuGram temporary AltStore build " + target_bundle_id
    result["AppIDName"] = target_bundle_id
    result["IsXcodeManaged"] = False
    result["DeveloperCertificates"] = [certificate_der]
    result.pop("DER-Encoded-Profile", None)

    entitlements["application-identifier"] = target_app_id
    entitlements["com.apple.developer.team-identifier"] = team_id
    if "com.apple.security.application-groups" in entitlements:
        entitlements["com.apple.security.application-groups"] = ["group." + bundle_id]
    if "keychain-access-groups" in entitlements:
        entitlements["keychain-access-groups"] = [team_id + ".*", "com.apple.token"]
    if "aps-environment" in entitlements:
        entitlements["aps-environment"] = "development"
    entitlements["get-task-allow"] = True
    result["Entitlements"] = entitlements
    return result


def decode_mobileprovision(path):
    decoded = subprocess.check_output(
        ["security", "cms", "-D", "-i", str(path)], stderr=subprocess.PIPE
    )
    return plistlib.loads(decoded)


def create_profiles(source, destination, *, bundle_id, team_id):
    if not re.fullmatch(r"[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+", bundle_id):
        raise ValueError("Invalid reverse-DNS bundle identifier")
    if not re.fullmatch(r"[A-Z0-9]{10}", team_id):
        raise ValueError("Invalid temporary team identifier")
    if not (source / "certs" / "SelfSigned.p12").is_file():
        raise FileNotFoundError("Pinned upstream fake-codesigning SelfSigned.p12 is missing")
    source_profiles = source / "profiles"
    files = sorted(path for path in source_profiles.glob("*.mobileprovision") if path.name in PROFILE_SUFFIXES)
    if "Telegram.mobileprovision" not in {path.name for path in files}:
        raise FileNotFoundError("Pinned upstream Telegram.mobileprovision is missing")

    make_dir = source.parent / "Make"
    sys.path.insert(0, str(make_dir))
    from GenerateProfiles import (  # pylint: disable=import-outside-toplevel
        cleanup_temp_keychain,
        get_certificate_base64_from_p12,
        get_signing_identity_from_p12,
        setup_temp_keychain,
    )

    p12 = source / "certs" / "SelfSigned.p12"
    cert_der = base64.b64decode(get_certificate_base64_from_p12(str(p12), ""))
    identity = get_signing_identity_from_p12(str(p12), "")
    if not identity:
        raise RuntimeError("Could not read the upstream fake signing identity")

    destination.mkdir(parents=True, exist_ok=True)
    (destination / "profiles").mkdir(exist_ok=True)
    (destination / "certs").mkdir(exist_ok=True)
    for certificate in (source / "certs").iterdir():
        if certificate.is_file() and certificate.suffix.lower() in {".p12", ".cer"}:
            shutil.copyfile(certificate, destination / "certs" / certificate.name)

    keychain = setup_temp_keychain(str(p12), "")
    try:
        with tempfile.TemporaryDirectory(prefix="ayu-altstore-profile-") as temporary:
            for profile_path in files:
                original = decode_mobileprovision(profile_path)
                original_team = (original.get("TeamIdentifier") or [None])[0]
                if original_team != team_id:
                    raise ValueError(
                        f"Pinned profile team changed for {profile_path.name}; review the new upstream material"
                    )
                updated = rewrite_profile(
                    original,
                    bundle_id=bundle_id,
                    team_id=team_id,
                    suffix=PROFILE_SUFFIXES[profile_path.name],
                    certificate_der=cert_der,
                )
                unsigned = Path(temporary) / (profile_path.name + ".plist")
                output = destination / "profiles" / profile_path.name
                unsigned.write_bytes(plistlib.dumps(updated, fmt=plistlib.FMT_XML, sort_keys=True))
                subprocess.run(
                    [
                        "security", "cms", "-S", "-k", keychain, "-N", identity,
                        "-i", str(unsigned), "-o", str(output),
                    ],
                    check=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE,
                )
                # Verify CMS decoding and critical fields before Make.py consumes this profile.
                verified = decode_mobileprovision(output)
                actual_id = verified.get("Entitlements", {}).get("application-identifier")
                expected_id = team_id + "." + bundle_id + PROFILE_SUFFIXES[profile_path.name]
                if actual_id != expected_id:
                    raise RuntimeError(f"Signed profile has an unexpected application ID: {profile_path.name}")
                print("Prepared temporary profile " + profile_path.name)
    finally:
        cleanup_temp_keychain(keychain)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path, help="pinned Telegram fake-codesigning directory")
    parser.add_argument("--destination", required=True, type=Path, help="temporary output directory")
    parser.add_argument("--bundle-id", required=True)
    parser.add_argument("--team-id", required=True)
    args = parser.parse_args()
    try:
        create_profiles(args.source, args.destination, bundle_id=args.bundle_id, team_id=args.team_id)
    except Exception as error:
        print("Could not prepare temporary AltStore signing profiles: " + str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
