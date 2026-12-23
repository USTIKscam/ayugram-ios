import csv
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
INVENTORY = ROOT / "docs" / "ios_license_inventory.csv"
SPDX_INVENTORY = ROOT / "docs" / "ios_spdx_inventory.csv"
IOS_CHECKOUT = ROOT / "ios-client"


class IOSLicenseInventoryTests(unittest.TestCase):
    def test_spdx_audit_cli_exposes_help(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "audit_ios_spdx.py"), "--help"],
            capture_output=True,
            text=True,
            check=False,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--ios-dir", result.stdout)
        self.assertIn("--output", result.stdout)

    def test_inventory_has_unique_paths_and_explicit_review_boundary(self):
        with INVENTORY.open(encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle))

        self.assertEqual(len(rows), 60)
        paths = [row["path"] for row in rows]
        self.assertEqual(len(paths), len(set(paths)))
        self.assertTrue(all(row["license_hint"] for row in rows))
        self.assertTrue(
            all(row["review_status"] == "TEXT_CLASSIFIED_NOT_LINKAGE_REVIEWED" for row in rows)
        )

    def test_special_and_composite_notices_keep_specific_hints(self):
        with INVENTORY.open(encoding="utf-8-sig", newline="") as handle:
            rows = {row["path"]: row for row in csv.DictReader(handle)}

        self.assertIn("Tomorrow Open Source Technology License 1.0", rows[
            "submodules\\CompanionRenderer\\Resources\\LICENSE.txt"
        ]["license_hint"])
        self.assertIn("Mixed OpenSSL/ISC", rows["third-party\\boringssl\\LICENSE"]["license_hint"])
        self.assertIn("GPL-3.0", rows[
            "submodules\\ffmpeg\\Sources\\FFMpeg\\ffmpeg-8.1.2\\COPYING.GPLv3"
        ]["license_hint"])
        self.assertIn("FFmpeg mixed policy", rows[
            "submodules\\ffmpeg\\Sources\\FFMpeg\\ffmpeg-8.1.2\\LICENSE.md"
        ]["license_hint"])

    def test_spdx_inventory_tracks_source_identifiers_without_claiming_linkage(self):
        with SPDX_INVENTORY.open(encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle))

        self.assertEqual(len(rows), 284)
        paths = [row["path"] for row in rows]
        self.assertEqual(len(paths), len(set(paths)))
        self.assertTrue(all((IOS_CHECKOUT / path).is_file() for path in paths))
        self.assertTrue(all(row["spdx_expression"] for row in rows))
        self.assertTrue(
            all(row["review_status"] == "SOURCE_IDENTIFIER_FOUND_LINKAGE_UNREVIEWED" for row in rows)
        )


if __name__ == "__main__":
    unittest.main()
