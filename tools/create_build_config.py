#!/usr/bin/env python3
"""Create a private build configuration from Telegram's pinned template."""
import json
import os
import pathlib
import re
import sys

repo = pathlib.Path(os.environ.get("TELEGRAM_SOURCE", "ios-client"))
template = repo / "build-system/template_minimal_development_configuration.json"
required = ["TG_API_ID", "TG_API_HASH", "APP_BUNDLE_ID", "APP_URL_SCHEME"]
missing = [key for key in required if not os.environ.get(key)]
if missing:
    print("Missing required environment values: " + ", ".join(missing), file=sys.stderr)
    raise SystemExit(2)
api_id = os.environ["TG_API_ID"]
api_hash = os.environ["TG_API_HASH"]
bundle_id = os.environ["APP_BUNDLE_ID"]
scheme = os.environ["APP_URL_SCHEME"]
team_id = os.environ.get("APPLE_TEAM_ID", "")
if not api_id.isdecimal():
    raise SystemExit("TG_API_ID must be numeric")
if not re.fullmatch(r"[A-Fa-f0-9]{32}", api_hash):
    raise SystemExit("TG_API_HASH must be 32 hexadecimal characters")
if not re.fullmatch(r"[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+", bundle_id):
    raise SystemExit("APP_BUNDLE_ID must be an owner-controlled reverse-DNS identifier")
if not re.fullmatch(r"[A-Za-z][A-Za-z0-9+.-]*", scheme):
    raise SystemExit("APP_URL_SCHEME has invalid characters")
if team_id and not re.fullmatch(r"[A-Z0-9]{10}", team_id):
    raise SystemExit("APPLE_TEAM_ID must be a 10-character Apple Team ID")
config = json.loads(template.read_text(encoding="utf-8"))
config.update({
    "bundle_id": bundle_id,
    "api_id": api_id,
    "api_hash": api_hash,
    "team_id": team_id,
    "app_specific_url_scheme": scheme,
    "is_internal_build": "true",
    "is_appstore_build": "false",
    "appstore_id": "0",
    "enable_siri": False,
    "enable_icloud": False,
})
out = pathlib.Path(os.environ.get("BUILD_CONFIG_PATH", ".build-config.json"))
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
try:
    out.chmod(0o600)
except OSError:
    pass
print(f"Wrote build configuration to {out}; secret values were not logged")
