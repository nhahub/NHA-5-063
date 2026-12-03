import json, os
import numpy as np, pandas as pd
from PIL import Image
from m3_cv import calibrate
from m3_cv.config import COLOUR_FAMILIES, MASTER_5, UNDETERMINED
from m3_cv.cv_infer import CVInference, MockCV, benchmark
from m3_cv.evaluate import evaluate_arrays, manual_eval, write_evidence


def _fake_val(tmp_path, n=3000, seed=0):
    rng = np.random.default_rng(seed)
    ty = rng.integers(0, 5, n); cy = rng.integers(-1, 13, n)
    tl = rng.normal(0, 1, (n, 5)); cl = rng.normal(0, 1, (n, 13))
    ok = rng.random(n) < 0.8
    tl[np.arange(n), np.where(ok, ty, (ty + 1) % 5)] += 6
    okc = rng.random(n) < 0.7
    cl[np.arange(n), np.where(okc, np.maximum(cy, 0), 0)] += 6
    np.savez(tmp_path / "val_logits.npz", type_logits=tl, colour_logits=cl, type_y=ty, colour_y=cy,
             ids=np.array([str(i) for i in range(n)]))


def test_calibrate_writes_frozen_thresholds(tmp_path):
    _fake_val(tmp_path)
    calibrate.main(["--artifacts", str(tmp_path)])
    thr = json.load(open(tmp_path / "thresholds.json"))
    assert thr["fitted_on"] == "validation only" and thr["version"].startswith("thr-")
    for k in ("type", "colour"):
        assert thr[k]["ece_after"] <= thr[k]["ece_before"] + 1e-9
        assert 0.3 <= thr[k]["threshold"] <= 0.995
    assert os.path.exists(tmp_path / "reliability_type.png")


def _thr():
    return {"version": "thr-test", "frozen_at_utc": "x", "weights_sha256": "w",
            "type": {"temperature": 1.0, "threshold": 0.6}, "colour": {"temperature": 1.0, "threshold": 0.6}}


def test_evaluate_arrays_counts_abstentions_and_masks_neutral(tmp_path):
    rng = np.random.default_rng(3)
    n = 400
    ty = rng.integers(0, 5, n); cy = rng.integers(-1, 13, n)
    tl = rng.normal(0, 1, (n, 5)); tl[np.arange(n), ty] += 4
    cl = rng.normal(0, 1, (n, 13)); cl[np.arange(n), np.maximum(cy, 0)] += 4
    ids = np.array([str(i) for i in range(n)])
    res = evaluate_arrays(ids, ty, cy, tl, cl, _thr())
    m = res["metrics"]
    assert m["colour"]["closed_set"]["n"] == int((cy >= 0).sum())
    pred = res["predictions"]
    assert (pred.pred_type == UNDETERMINED).sum() == m["type"]["abstention_aware"]["abstained"]
    assert set(pred.pred_type.unique()) <= set(MASTER_5) | {UNDETERMINED}
    write_evidence(str(tmp_path / "ev"), res, {"run_at_utc": "t", "git_sha": "g", "model_version": "m",
                                                "thresholds_version": "thr-test"}, {})
    for f in ("metrics.json", "predictions.csv", "error_cases.csv", "evaluation_summary.md",
              "confusion_matrix_type.png", "confusion_matrix_colour.png", "run_config.json"):
        assert (tmp_path / "ev" / f).exists(), f


def test_manual_eval_undetermined_is_not_correct(tmp_path):
    pred = pd.DataFrame({"id": ["1", "2", "3"], "pred_type": ["apparel", UNDETERMINED, "footwear"],
                         "type_conf": [.9, .4, .8], "pred_colour": ["red", "blue", UNDETERMINED],
                         "colour_conf": [.9, .9, .3]})
    man = pd.DataFrame({"source_product_id": ["1", "2", "3"], "true_master_5": ["apparel", "apparel", "footwear"],
                        "true_colour_family": ["red", "blue", "green"]})
    man.to_csv(tmp_path / "m.csv", index=False)
    r = manual_eval(pred, str(tmp_path / "m.csv"), None, None)
    assert r["type"]["strict_accuracy"] == 2 / 3 and r["type"]["selective_accuracy"] == 1.0
    assert r["colour"]["coverage"] == 2 / 3


def _cv(unreadable=False):
    def model_fn(img):
        t = np.array([0.1, 5.0, 0.1, 0.1, 0.1]); c = np.zeros(13); c[3] = 4.0   # apparel / blue
        return t, c
    return CVInference(model_fn, _thr(), "cv-test")


def test_cv_infer_returns_contract_fields():
    ev = _cv().predict(Image.new("RGB", (60, 80), (30, 60, 200)), "L-1")
    for k in ("listing_id", "predicted_type", "predicted_color", "type_confidence", "color_confidence",
              "clip_type", "image_flags", "model_version"):
        assert k in ev
    assert ev["predicted_type"] == "apparel" and ev["predicted_color"] == "blue"
    assert ev["model_version"] == "cv-test+thr-test"


def test_cv_infer_never_raises_on_bad_input():
    for bad in (None, "/no/such/file.jpg", b"not an image"):
        ev = _cv().predict(bad, "L-2")
        assert ev["predicted_type"] == UNDETERMINED and "IMAGE_UNREADABLE" in ev["image_flags"]


def test_low_confidence_becomes_undetermined_with_flag():
    thr = _thr(); thr["type"]["threshold"] = 0.999
    cv = CVInference(lambda im: (np.array([1.0, 1.2, 1, 1, 1]), np.zeros(13)), thr, "cv-test")
    ev = cv.predict(Image.new("RGB", (60, 80), (30, 60, 200)), "L-3")
    assert ev["predicted_type"] == UNDETERMINED and "LOW_CONFIDENCE_TYPE" in ev["image_flags"]
    assert ev["extras"]["raw_type"] in MASTER_5


def test_mock_is_deterministic_and_valid():
    a, b = MockCV().predict(None, "X"), MockCV().predict(None, "X")
    assert a == b and a["predicted_type"] in MASTER_5 and a["predicted_color"] in COLOUR_FAMILIES


def test_benchmark_reports_median_and_p95():
    r = benchmark(_cv(), [Image.new("RGB", (60, 80), (200, 200, 200))], warmup=2, n=20)
    assert r["n"] == 20 and r["p95_ms"] >= r["median_ms"] >= 0
