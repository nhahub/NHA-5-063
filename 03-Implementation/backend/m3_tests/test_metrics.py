import numpy as np
from m3_cv.metrics import (abstention_metrics, classification_summary, ece, fit_temperature, nll,
                           select_threshold, softmax)


def _overconfident(n=4000, k=5, seed=0):
    rng = np.random.default_rng(seed)
    y = rng.integers(0, k, n)
    logits = rng.normal(0, 1, (n, k))
    right = rng.random(n) < 0.7                      # only 70% correct but very confident
    logits[np.arange(n), np.where(right, y, (y + 1) % k)] += 8.0
    return logits, y


def test_softmax_rows_sum_to_one():
    p = softmax(np.random.randn(10, 5))
    assert np.allclose(p.sum(1), 1)


def test_temperature_scaling_reduces_ece_and_nll():
    lg, y = _overconfident()
    T = fit_temperature(lg, y)
    assert T > 1.5                                   # overconfident model -> T > 1
    assert ece(softmax(lg, T), y) < ece(softmax(lg), y)
    assert nll(lg, y, T) < nll(lg, y, 1.0)


def test_perfect_calibration_has_small_ece():
    rng = np.random.default_rng(1)
    n = 20000
    conf = rng.uniform(0.4, 1.0, n)
    y = np.zeros(n, dtype=int)
    correct = rng.random(n) < conf
    p = np.zeros((n, 2)); p[:, 0] = np.where(correct, conf, 1 - conf); p[:, 1] = 1 - p[:, 0]
    # top-1 prob = max; label chosen so accuracy ~ confidence
    top = p.argmax(1)
    y = np.where(correct, top, 1 - top)
    assert ece(p, y) < 0.03


def test_select_threshold_meets_target_when_possible():
    lg, y = _overconfident()
    p = softmax(lg, fit_temperature(lg, y))
    r = select_threshold(p, y, target_accuracy=0.85, min_coverage=0.3)
    assert r["coverage"] >= 0.3
    if r["target_met"]:
        assert r["selective_accuracy"] >= 0.85


def test_select_threshold_never_claims_unmet_target():
    rng = np.random.default_rng(0)
    p = softmax(rng.normal(size=(500, 5)))
    y = rng.integers(0, 5, 500)                      # random labels: 0.99 accuracy impossible
    r = select_threshold(p, y, target_accuracy=0.99, min_coverage=0.5)
    assert r["target_met"] is False


def test_abstained_predictions_are_never_correct():
    p = np.array([[0.9, 0.1], [0.55, 0.45], [0.2, 0.8], [0.6, 0.4]])
    y = np.array([0, 0, 1, 1])
    m = abstention_metrics(y, p, threshold=0.7, labels=["a", "b"])
    assert m["abstained"] == 2 and abs(m["coverage"] - 0.5) < 1e-9
    assert abs(m["strict_accuracy"] - 0.5) < 1e-9    # 2 correct of 4, abstentions count as wrong
    assert m["selective_accuracy"] == 1.0


def test_macro_f1_exposes_minority_class_failure():
    y = np.array([0] * 98 + [1] * 2)
    pred = np.zeros(100, dtype=int)                  # never predicts the minority class
    s = classification_summary(y, pred, ["major", "minor"])
    assert s["accuracy"] == 0.98 and s["macro_f1"] < 0.6
