from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_ios_workflows_shallow_fetch_exact_pinned_submodules_and_fallback():
    workflows = (
        ROOT / ".github/workflows/ios-simulator.yml",
        ROOT / ".github/workflows/ios-device.yml",
        ROOT / ".github/workflows/ios-altstore-device.yml",
    )

    for workflow in workflows:
        source = workflow.read_text(encoding="utf-8")
        assert "submodule update --init --recursive --depth=1 --jobs=8" in source
        assert "retrying exact superproject-pinned revisions with normal history depth" in source
        assert "submodule status --recursive | tee \"$RUNNER_TEMP/submodule-status.txt\"" in source
        assert "grep -Eq '^[+-U]' \"$RUNNER_TEMP/submodule-status.txt\"" in source
