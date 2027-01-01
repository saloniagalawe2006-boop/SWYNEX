"""Sample build step: validated pipeline data -> output/summary.json."""
import collections
import csv
import json
import sys
from pathlib import Path

from validate import validate


def summarize(text):
    """Return totals for valid data; raise ValueError for invalid data."""
    count, errors = validate(text)
    if errors:
        raise ValueError("; ".join(errors[:5]))
    rows = list(csv.DictReader(text.lstrip("\ufeff").splitlines()))
    return {
        "records": count,
        "total_duration_seconds": sum(int(r["duration_seconds"]) for r in rows),
        "by_status": dict(sorted(collections.Counter(r["status"] for r in rows).items())),
    }


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    data = (root / "data" / "pipeline-runs.csv").read_text(encoding="utf-8")
    try:
        summary = summarize(data)
    except ValueError as error:
        sys.exit(f"BUILD FAILED: {error}")
    (root / "output").mkdir(exist_ok=True)
    (root / "output" / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary))
