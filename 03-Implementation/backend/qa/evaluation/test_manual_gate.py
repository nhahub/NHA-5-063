import pytest
from manual_gate import validate_ground_truth


def valid_case():
    return {
        "manual_case_id": "TEST-001",
        "split": "test",
        "cross_split_exact_duplicate": "False",
        "human_approval": "APPROVED",
        "reviewer_id": "TEST_REVIEWER",
        "author_id": "TEST_AUTHOR"
    }


def test_approved_case():
    assert validate_ground_truth([valid_case()])


def test_pending_approval():
    row = valid_case()
    row["human_approval"] = "PENDING"
    with pytest.raises(ValueError, match="Pending approval"):
        validate_ground_truth([row])


def test_image_leakage():
    row = valid_case()
    row["cross_split_exact_duplicate"] = "True"
    with pytest.raises(ValueError, match="Image leakage"):
        validate_ground_truth([row])


def test_same_reviewer_and_author():
    row = valid_case()
    row["reviewer_id"] = row["author_id"]
    with pytest.raises(ValueError, match="Independent reviewer"):
        validate_ground_truth([row])


def test_missing_reviewer():
    row = valid_case()
    row["reviewer_id"] = ""
    with pytest.raises(ValueError, match="Missing reviewer"):
        validate_ground_truth([row])


def test_non_test_split():
    row = valid_case()
    row["split"] = "train"
    with pytest.raises(ValueError, match="Non-test case"):
        validate_ground_truth([row])


def test_duplicate_case():
    with pytest.raises(ValueError, match="duplicate"):
        validate_ground_truth([valid_case(), valid_case()])


def test_empty_ground_truth():
    with pytest.raises(ValueError, match="Empty ground truth"):
        validate_ground_truth([])
