import numpy as np, pandas as pd, pytest
from PIL import Image
from m3_cv.data import assert_disjoint, exact_duplicate_audit, load_split


def _mk(tmp_path, split, ids, labels=None, colour="blue", fill=None):
    d = tmp_path / "imgs" / split; d.mkdir(parents=True, exist_ok=True)
    rows = []
    for i in ids:
        Image.fromarray(np.full((20, 20, 3), fill if fill is not None else (i * 7) % 255, np.uint8)).save(d / f"{i}.jpg")
        rows.append({"id": str(i), "image_path": "/nonexistent/colab/path.jpg", "master_5": "apparel",
                     "colour_family": colour})
    p = tmp_path / f"{split}.csv"; pd.DataFrame(rows).to_csv(p, index=False)
    return str(p)


def test_images_resolve_by_id_when_image_path_is_stale(tmp_path):
    csv = _mk(tmp_path, "train", [1, 2, 3])
    df = load_split(csv, str(tmp_path / "imgs"))
    assert len(df) == 3 and df["img"].str.endswith(".jpg").all()


def test_neutral_colours_are_masked(tmp_path):
    csv = _mk(tmp_path, "train", [1, 2], colour="unknown")
    df = load_split(csv, str(tmp_path / "imgs"))
    assert (df.colour_idx == -1).all() and (df.type_idx >= 0).all()


def test_quarantined_ids_are_removed(tmp_path):
    csv = _mk(tmp_path, "train", [1, 2, 3])
    q = tmp_path / "q.csv"; pd.DataFrame({"id": ["2"]}).to_csv(q, index=False)
    df = load_split(csv, str(tmp_path / "imgs"), str(q))
    assert sorted(df["id"]) == ["1", "3"]


def test_disjoint_guard_raises_on_overlap(tmp_path):
    a = load_split(_mk(tmp_path, "train", [1, 2]), str(tmp_path / "imgs"))
    b = load_split(_mk(tmp_path, "val", [2, 9]), str(tmp_path / "imgs"))
    with pytest.raises(AssertionError):
        assert_disjoint({"train": a, "val": b})


def test_exact_duplicate_audit_finds_identical_bytes(tmp_path):
    a = load_split(_mk(tmp_path, "train", [5], fill=100), str(tmp_path / "imgs"))
    b = load_split(_mk(tmp_path, "test", [6], fill=100), str(tmp_path / "imgs"))  # different id, identical pixels
    assert len(exact_duplicate_audit({"train": a, "test": b})) == 2


def test_exact_duplicate_audit_clean_when_all_images_differ(tmp_path):
    a = load_split(_mk(tmp_path, "train", [5], fill=10), str(tmp_path / "imgs"))
    b = load_split(_mk(tmp_path, "test", [6], fill=200), str(tmp_path / "imgs"))
    assert len(exact_duplicate_audit({"train": a, "test": b})) == 0
