"""Combine SmartListing processed splits into the M6 split-audit manifest.

Does not modify the original CSV files. Uses only the Python standard library.
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

SPLITS = (
    ("train", "train.csv"),
    ("validation", "val.csv"),
    ("test", "test.csv"),
)


def create_manifest(data_dir: Path, output: Path, type_column: str) -> int:
    # Validate everything before creating the output, so a missing split does not
    # accidentally leave a partial audit manifest behind.
    required = {"id", type_column, "colour_family"}
    for _, filename in SPLITS:
        path = data_dir / filename
        if not path.is_file():
            raise FileNotFoundError(f"Missing processed split: {path}")
        with path.open("r", encoding="utf-8-sig", newline="") as source:
            reader = csv.DictReader(source)
            columns = set(reader.fieldnames or [])
            missing = required - columns
            if missing:
                raise ValueError(f"{path}: missing columns {sorted(missing)}")

    output.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with output.open("w", encoding="utf-8-sig", newline="") as target:
        writer = csv.DictWriter(
            target,
            fieldnames=["product_id", "split", "label_type", "label_color", "image_path"],
        )
        writer.writeheader()
        for split_name, filename in SPLITS:
            with (data_dir / filename).open("r", encoding="utf-8-sig", newline="") as source:
                for row in csv.DictReader(source):
                    writer.writerow({
                        "product_id": (row["id"] or "").strip(),
                        "split": split_name,
                        "label_type": (row[type_column] or "").strip(),
                        "label_color": (row["colour_family"] or "").strip(),
                        "image_path": (row.get("image_path") or "").strip(),
                    })
                    count += 1
    return count


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate an M6 audit manifest from processed CSVs")
    parser.add_argument("--data-dir", type=Path, default=Path("data/processed"))
    parser.add_argument("--type-column", choices=("canonical_group", "master_5"),
                        default="master_5",
                        help="Choose the team-approved product-type evaluation level")
    parser.add_argument("--output", type=Path, default=Path("qa/split_manifest.csv"))
    args = parser.parse_args()
    rows = create_manifest(args.data_dir, args.output, args.type_column)
    print(f"Created {args.output} with {rows} rows; label_type source = {args.type_column}")
    print("Original train.csv, val.csv and test.csv were not modified")


if __name__ == "__main__":
    main()
