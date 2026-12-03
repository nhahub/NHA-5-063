"""Loading the cleaned split CSVs, resolving image files, and leakage guards."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Dict, Iterable, Optional

import pandas as pd

from .config import (COL_COLOUR, COL_ID, COL_IMAGE, COL_TYPE, COLOUR_FAMILIES,
                     MASTER_5, NEUTRAL_COLOURS)

IMG_EXT = {".jpg", ".jpeg", ".png", ".webp"}


def build_image_index(image_root: str | os.PathLike) -> Dict[str, str]:
    """Map file stem (the product id) -> absolute path, searching image_root recursively.

    `image_path` columns are environment-specific (Colab / Drive paths), so ids are the
    portable key. If the same stem appears in two places the first one wins and the
    duplicate count is reported by `index_stats`.
    """
    index: Dict[str, str] = {}
    for dirpath, _, files in os.walk(image_root):
        for f in files:
            p = Path(f)
            if p.suffix.lower() in IMG_EXT:
                index.setdefault(p.stem, os.path.join(dirpath, f))
    return index


def load_split(csv_path: str, image_root: Optional[str] = None,
               quarantine_csv: Optional[str] = None, strict: bool = False,
               index: Optional[Dict[str, str]] = None) -> pd.DataFrame:
    """Read a cleaned split CSV and return rows with resolvable images and valid labels.

    Adds columns: `img` (resolved path), `type_idx`, `colour_idx` (-1 = neutral/masked).
    Rows listed in the quarantine CSV (if given) are removed as a safety net.
    """
    df = pd.read_csv(csv_path, dtype={COL_ID: str})
    n0 = len(df)
    for col in (COL_ID, COL_TYPE, COL_COLOUR):
        if col not in df.columns:
            raise KeyError(f"{csv_path}: missing required column '{col}'. Found: {list(df.columns)}")

    if quarantine_csv and os.path.exists(quarantine_csv):
        q = pd.read_csv(quarantine_csv, dtype=str)
        qcol = COL_ID if COL_ID in q.columns else ("product_id" if "product_id" in q.columns else None)
        if qcol:
            df = df[~df[COL_ID].isin(set(q[qcol]))]

    df[COL_TYPE] = df[COL_TYPE].astype(str).str.strip().str.lower()
    df[COL_COLOUR] = df[COL_COLOUR].astype(str).str.strip().str.lower()
    bad_type = ~df[COL_TYPE].isin(MASTER_5)
    if bad_type.any():
        msg = f"{csv_path}: {int(bad_type.sum())} rows with unknown master_5 labels: {df.loc[bad_type, COL_TYPE].unique()[:5]}"
        if strict:
            raise ValueError(msg)
        print("WARNING:", msg, "- dropped")
        df = df[~bad_type]

    if index is None and image_root:
        index = build_image_index(image_root)

    def resolve(row) -> Optional[str]:
        p = row.get(COL_IMAGE) if COL_IMAGE in row else None
        if isinstance(p, str) and os.path.exists(p):
            return p
        return (index or {}).get(str(row[COL_ID]))

    df = df.copy()
    df["img"] = [resolve(r) for r in df.to_dict("records")]
    missing = df["img"].isna().sum()
    if missing:
        msg = f"{csv_path}: {int(missing)} of {len(df)} rows have no image file on disk"
        if strict:
            raise FileNotFoundError(msg)
        print("WARNING:", msg, "- dropped (check image_root / unzip step)")
        df = df[df["img"].notna()]

    df["type_idx"] = df[COL_TYPE].map({c: i for i, c in enumerate(MASTER_5)}).astype(int)
    cmap = {c: i for i, c in enumerate(COLOUR_FAMILIES)}
    df["colour_idx"] = df[COL_COLOUR].map(cmap).fillna(-1).astype(int)  # neutral -> -1
    print(f"{os.path.basename(csv_path)}: {n0} rows read -> {len(df)} usable "
          f"({int((df.colour_idx >= 0).sum())} with a supervised colour label)")
    return df.reset_index(drop=True)


def assert_disjoint(splits: Dict[str, pd.DataFrame]) -> None:
    """Hard guard: a product id may appear in exactly one split."""
    names = list(splits)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            overlap = set(splits[a][COL_ID]) & set(splits[b][COL_ID])
            if overlap:
                raise AssertionError(f"Product-ID leakage between {a} and {b}: {len(overlap)} ids, e.g. {sorted(overlap)[:5]}")
    print("OK: product ids are disjoint across", names)


def sha256_file(path: str, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def exact_duplicate_audit(splits: Dict[str, pd.DataFrame]) -> pd.DataFrame:
    """SHA-256 of the image bytes; returns rows whose hash occurs in more than one split.

    The 28 Nov audit quarantined 334 such groups; after cleaning this must return 0 rows.
    """
    recs = []
    for name, df in splits.items():
        for pid, p in zip(df[COL_ID], df["img"]):
            recs.append((name, pid, sha256_file(p)))
    h = pd.DataFrame(recs, columns=["split", "id", "sha256"])
    nsplit = h.groupby("sha256")["split"].nunique()
    leaked = h[h["sha256"].isin(nsplit[nsplit > 1].index)]
    print(f"Exact cross-split duplicate images: {leaked['sha256'].nunique()} groups / {len(leaked)} rows")
    return leaked.sort_values("sha256")


def class_counts(df: pd.DataFrame) -> pd.DataFrame:
    t = df[COL_TYPE].value_counts().reindex(MASTER_5).fillna(0).astype(int)
    c = df[COL_COLOUR].value_counts().reindex(COLOUR_FAMILIES + sorted(NEUTRAL_COLOURS)).fillna(0).astype(int)
    return pd.concat({"type": t, "colour": c})
