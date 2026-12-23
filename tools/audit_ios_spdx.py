#!/usr/bin/env python3
"""Inventory source files that declare SPDX identifiers in the pinned iOS checkout."""

from __future__ import annotations

import csv
import argparse
import re
import subprocess
from pathlib import Path


SPDX_PATTERN = re.compile(r"SPDX-License-Identifier:\s*(.*?)\s*(?:\*/)?$")


def collect_spdx_rows(ios_dir: Path) -> list[dict[str, str]]:
    result = subprocess.run(
        ["git", "-C", str(ios_dir), "grep", "-n", "-I", "-e", "SPDX-License-Identifier", "--", "submodules/", "third-party/"],
        check=True,
        capture_output=True,
    )
    expressions_by_path: dict[str, set[str]] = {}
    for raw_line in result.stdout.splitlines():
        pieces = raw_line.decode("utf-8", errors="replace").split(":", 2)
        if len(pieces) != 3:
            continue
        relative_path, _, source_line = pieces
        match = SPDX_PATTERN.search(source_line)
        if match:
            expressions_by_path.setdefault(relative_path, set()).add(match.group(1).strip())
    rows = [
        {
            "path": relative_path,
            "spdx_expression": "; ".join(sorted(expressions)),
            "review_status": "SOURCE_IDENTIFIER_FOUND_LINKAGE_UNREVIEWED",
        }
        for relative_path, expressions in expressions_by_path.items()
    ]
    return sorted(rows, key=lambda row: row["path"].casefold())


def write_inventory(ios_dir: Path, output_path: Path) -> int:
    rows = collect_spdx_rows(ios_dir)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["path", "spdx_expression", "review_status"])
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(
        description="Inventory SPDX declarations in the pinned Telegram-iOS checkout."
    )
    parser.add_argument(
        "--ios-dir",
        type=Path,
        default=root / "ios-client",
        help="Telegram-iOS checkout to scan (default: %(default)s)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=root / "docs" / "ios_spdx_inventory.csv",
        help="CSV inventory output path (default: %(default)s)",
    )
    args = parser.parse_args()
    ios_dir = args.ios_dir
    output_path = args.output
    count = write_inventory(ios_dir.resolve(), output_path.resolve())
    print(f"Recorded {count} source files with SPDX identifiers in {output_path}")
    print("Source identifiers do not establish build inclusion or final-binary license obligations.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
