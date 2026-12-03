"""Data-only protocol checks; do not imply image or real-model evaluation."""
import csv
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / 'qa' / 'split_manifest.csv'
LABELS = {'apparel', 'accessories', 'footwear', 'personal care', 'other'}

def load_rows():
    with MANIFEST.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))

def test_approved_five_classes():
    assert {r['label_type'] for r in load_rows()} == LABELS

def test_manifest_ids_unique_and_splits_correct():
    rows = load_rows()
    assert len(rows) == 44419
    assert len({r['product_id'] for r in rows}) == len(rows)
    assert Counter(r['split'] for r in rows) == {'train': 31093, 'validation': 6663, 'test': 6663}
    assert all(r['label_type'] and r['label_color'] for r in rows)

def test_other_limited_support_counts():
    counts = Counter(r['split'] for r in load_rows() if r['label_type'] == 'other')
    assert counts == {'train': 94, 'validation': 20, 'test': 17}
