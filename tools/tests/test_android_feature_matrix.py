import csv
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_flexible_history_risk_matches_existing_cached_media_port():
    with (ROOT / "docs" / "ANDROID_FEATURES.csv").open(
        encoding="utf-8-sig", newline=""
    ) as handle:
        row = next(item for item in csv.DictReader(handle) if item["ID"] == "README-A08")

    assert "already-cached permitted media" in row["risk"]
    assert "media copying is still unported" not in row["risk"]
    assert "no remote fetching" in row["risk"]
    assert row["implementation_status"] == "IMPLEMENTED_UNVERIFIED"
    assert "Implemented iOS adaptation" in row["blocker"]
    assert "Full Bazel compilation and iPhone checks" in row["blocker"]
