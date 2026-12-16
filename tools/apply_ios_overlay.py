#!/usr/bin/env python3
"""Apply project-owned Swift additions to the exact pinned Telegram-iOS checkout."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
EXPECTED_SHA = json.loads((ROOT / "UPSTREAM_LOCK.json").read_text(encoding="utf-8"))["ios"]["sha"]
OVERLAY = ROOT / "ios-overlay"
DESTINATION = Path("submodules/TelegramUI/Components/Settings/SettingsModel")
FILES = (
    (OVERLAY / "Sources/AyuGramMessageFilter.swift", DESTINATION / "Sources/AyuGramMessageFilter.swift"),
    (OVERLAY / "Tests/AyuGramMessageFilterTests.swift", DESTINATION / "Tests/AyuGramMessageFilterTests.swift"),
)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ios-dir", type=Path, required=True)
    parser.add_argument("--force", action="store_true", help="replace previously applied project overlay files")
    args = parser.parse_args()
    checkout = args.ios_dir.resolve()

    actual_sha = subprocess.check_output(
        ["git", "-C", str(checkout), "rev-parse", "HEAD"], text=True
    ).strip()
    if actual_sha != EXPECTED_SHA:
        raise SystemExit(f"Expected Telegram-iOS {EXPECTED_SHA}, found {actual_sha}")

    for source, relative_destination in FILES:
        if not source.is_file():
            raise SystemExit(f"Missing overlay file: {source}")
        destination = checkout / relative_destination
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.exists() and destination.read_bytes() != source.read_bytes() and not args.force:
            raise SystemExit(f"Refusing to overwrite differing source: {destination}")
        shutil.copyfile(source, destination)
        print(f"Applied {source.relative_to(ROOT)} -> {relative_destination}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
