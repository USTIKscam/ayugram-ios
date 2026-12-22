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
    assert "Secret Chat deletion/TTL paths" in row["risk"]
    assert row["implementation_status"] == "IMPLEMENTED_UNVERIFIED"
    assert "incoming Secret Chat deletion" in row["blocker"]
    assert "TTL expiry" in row["blocker"]
    assert "hook ordering, not runtime behavior" in row["blocker"]
