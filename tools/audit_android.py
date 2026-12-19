#!/usr/bin/env python3
"""Validate the checked-in AyuGram literal preference source ledger."""
from __future__ import annotations
import csv
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
ANDROID = ROOT / "android-reference"
CONFIG_REL = pathlib.Path("TMessagesProj/src/main/java/com/radolyn/ayugram/AyuConfig.java")
LEDGER = ROOT / "docs/ANDROID_FEATURES.csv"


def main() -> int:
    sha = subprocess.check_output(["git", "-C", str(ANDROID), "rev-parse", "HEAD"], text=True).strip()
    source = ANDROID / CONFIG_REL
    text = source.read_text(encoding="utf-8")
    found = {}
    pattern = re.compile(r'preferences\.get(Boolean|Int|Long|Float|String)\("([^"]+)",\s*(.*?)\);')
    for match in pattern.finditer(text):
        line = text.count("\n", 0, match.start()) + 1
        found[match.group(2)] = (match.group(1), match.group(3).strip(), line)

    with LEDGER.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        required_columns = {
            "ID", "feature", "android_file", "symbol", "ui", "preference_key",
            "default", "dependencies", "license", "risk", "source_status",
            "iOS_target", "priority", "test_id", "implementation_status", "blocker",
        }
        if set(reader.fieldnames or ()) != required_columns:
            print("FAIL feature matrix columns do not match the expected schema", file=sys.stderr)
            return 1
        rows = list(reader)

    malformed = [row.get("ID", "<unknown>") for row in rows if None in row or any(value is None for value in row.values())]
    if malformed:
        print("FAIL malformed CSV rows: " + ", ".join(malformed), file=sys.stderr)
        return 1
    allowed_statuses = {
        # Current audit status vocabulary from the master specification.
        "DISCOVERED", "VERIFIED_SOURCE", "IMPLEMENTED", "TESTED_SIM", "TESTED_DEVICE",
        "SOURCE_GAP", "PLATFORM_LIMIT", "TERMS_LIMIT", "OUT_OF_SCOPE", "BLOCKED",
        # Transitional implementation detail values retained for rows being normalized.
        "IMPLEMENTED_UNVERIFIED", "PARTIAL", "NOT_IMPLEMENTED", "NOT_APPLICABLE",
    }
    invalid_statuses = sorted({row["implementation_status"] for row in rows} - allowed_statuses)
    if invalid_statuses:
        print("FAIL invalid implementation_status values: " + ", ".join(invalid_statuses), file=sys.stderr)
        return 1
    ids = [row["ID"] for row in rows]
    if len(ids) != len(set(ids)):
        print("FAIL duplicate feature IDs in matrix", file=sys.stderr)
        return 1
    required_readme_ids = {f"README-A{index:02d}" for index in range(1, 18)} | {"README-Localization"}
    actual_readme_ids = {feature_id for feature_id in ids if feature_id.startswith("README-")}
    if actual_readme_ids != required_readme_ids:
        missing = sorted(required_readme_ids - actual_readme_ids)
        extra = sorted(actual_readme_ids - required_readme_ids)
        print(f"FAIL README/master feature ID mapping mismatch, missing={missing}, extra={extra}", file=sys.stderr)
        return 1
    # README-level features can repeat a preference key, so validate the
    # literal AyuConfig ledger rows independently from the feature matrix.
    preference_rows = [row for row in rows if row["ID"].startswith("AyuKey-")]
    by_key = {row["preference_key"]: row for row in preference_rows}
    if len(preference_rows) != len(by_key):
        print("FAIL duplicate preference keys in ledger", file=sys.stderr)
        return 1
    errors = []
    for key, (kind, default, line) in found.items():
        row = by_key.get(key)
        if row is None:
            errors.append(f"missing ledger key {key}")
            continue
        expected = f"{CONFIG_REL.as_posix()}@{sha}#L{line}"
        if row["android_file"] != expected:
            errors.append(f"{key}: source reference mismatch, expected {expected}")
        if row["default"].strip() != default:
            errors.append(f"{key}: default mismatch, expected {default!r}")
    extra = sorted(set(by_key) - set(found))
    if extra:
        errors.append("keys not declared in AyuConfig: " + ", ".join(extra))
    if errors:
        print("FAIL AyuGram source ledger validation", file=sys.stderr)
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(f"PASS {len(found)} literal AyuConfig preference declarations match ledger at {sha}")
    print(f"PASS feature matrix schema and {len(rows)} rows follow the master README ID map")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
