import csv
from collections import Counter
from pathlib import Path


def validate_ground_truth(rows):
    if not rows:
        raise ValueError("Empty ground truth")

    ids = set()

    for row in rows:
        case_id = row["manual_case_id"]

        if not case_id or case_id in ids:
            raise ValueError("Invalid or duplicate case ID")

        ids.add(case_id)

        if row["split"].lower() != "test":
            raise ValueError("Non-test case: " + case_id)

        if row["cross_split_exact_duplicate"].lower() != "false":
            raise ValueError("Image leakage: " + case_id)

        if row["human_approval"].upper() != "APPROVED":
            raise ValueError("Pending approval: " + case_id)

        if not row.get("reviewer_id", "").strip():
            raise ValueError("Missing reviewer: " + case_id)

        if row["reviewer_id"] == row.get("author_id"):
            raise ValueError("Independent reviewer required: " + case_id)

    return True


def main():
    path = Path("manual_visual_review.csv")

    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    print("Total cases:", len(rows))
    print("Approval:", dict(Counter(
        r["human_approval"] for r in rows
    )))

    try:
        validate_ground_truth(rows)
    except ValueError as exc:
        print("EVALUATION BLOCKED:", exc)
        raise SystemExit(2)

    print("GROUND TRUTH GATE PASSED")


if __name__ == "__main__":
    main()
