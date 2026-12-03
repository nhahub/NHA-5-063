import pytest
from metrics import binary_metrics


def test_lowercase_labels():
    r = binary_metrics(
        ["match", "mismatch"],
        ["match", "mismatch"]
    )
    assert r["accuracy"] == 1.0
    assert r["tp"] == 1
    assert r["tn"] == 1


def test_undetermined_is_not_match():
    r = binary_metrics(
        ["MATCH", "MISMATCH"],
        ["UNDETERMINED", "MISMATCH"]
    )
    assert r["tn"] == 0
    assert r["coverage"] == 0.5
    assert r["undetermined_rate"] == 0.5
    assert r["accuracy"] == 0.5
    assert r["covered_accuracy"] == 1.0


def test_all_undetermined():
    r = binary_metrics(
        ["MATCH", "MISMATCH"],
        ["UNDETERMINED", "UNDETERMINED"]
    )
    assert r["coverage"] == 0.0
    assert r["accuracy"] == 0.0
    assert r["covered_accuracy"] is None


def test_invalid_prediction():
    with pytest.raises(ValueError):
        binary_metrics(["MATCH"], ["UNKNOWN_LABEL"])


def test_ambiguous_ground_truth():
    with pytest.raises(ValueError):
        binary_metrics(["UNDETERMINED"], ["MATCH"])
