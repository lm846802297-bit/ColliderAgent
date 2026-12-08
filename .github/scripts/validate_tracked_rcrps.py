"""Validate tracked RCRPS records in canonical results directories."""

from pathlib import Path, PurePosixPath
import subprocess
import sys

RECORD_NAMES = {"run_manifest.json", "result_summary.json", "validation_report.json"}
EXCLUDED_COMPONENTS = {"tests", "fixtures", "__pycache__", ".venv", "node_modules"}


def select_records(paths):
    selected = []
    for value in paths:
        path = PurePosixPath(value)
        if (path.name in RECORD_NAMES and "results" in path.parts[:-1]
                and not EXCLUDED_COMPONENTS.intersection(path.parts)):
            selected.append(value)
    return sorted(selected)


def validate(root):
    tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=root)
    paths = [part.decode("utf-8", "surrogateescape") for part in tracked.split(b"\0") if part]
    records = select_records(paths)
    if not records:
        print("No tracked RCRPS result records found in results directories.")
        return
    validator = root / "docs" / "schemas" / "validate_result_records.py"
    for start in range(0, len(records), 50):
        subprocess.run(
            [sys.executable, str(validator), "--repo-root", str(root), *records[start:start + 50]],
            cwd=root, check=True,
        )
    print(f"Validated {len(records)} tracked RCRPS result record(s).")


if __name__ == "__main__":
    validate(Path(__file__).resolve().parents[2])
