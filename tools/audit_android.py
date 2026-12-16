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
        rows = list(csv.DictReader(handle))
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
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
