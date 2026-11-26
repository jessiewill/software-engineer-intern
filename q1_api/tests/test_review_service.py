from unittest.mock import Mock

import pytest

from app.services import review_service
from app.transitions import InvalidTransitionError

# tests for legal check
@pytest.mark.parametrize(
    "current_status, stage, decision, target_status",
    [
        # ocr done to stage 1 approve
        ("ocr_done", 1, "approve", "stage1_approved"),
        # ocr done to stage 1 reject
        ("ocr_done", 1, "reject", "stage1_rejected"),
        # stage 1 approve to stage 2 approve
        ("stage1_approved", 2, "approve", "stage2_approved"),
        # stage 1 approve to stage 2 reject
        ("stage1_approved", 2, "reject", "stage2_rejected"),
    ],
)
def test_valid_review(
    monkeypatch,
    current_status,
    stage,
    decision,
    target_status,
):
    find_case = Mock(return_value={
        "_id": "test-case",
        "status": current_status,
    })
    update_status = Mock(return_value=True)

    monkeypatch.setattr(
        review_service, "find_case_by_id", find_case
    )
    monkeypatch.setattr(
        review_service, "update_review_status", update_status
    )

    result = review_service.review_case(
        "test-case", stage, decision
    )

    assert result["previous_status"] == current_status
    assert result["status"] == target_status

    update_status.assert_called_once_with(
        case_id="test-case",
        expected_status=current_status,
        target_status=target_status,
        stage=stage,
        decision=decision,
        reviewed_at=result["reviewed_at"],
    )

# tests for illegal check
@pytest.mark.parametrize(
    "current_status, stage, decision",
    [
        # not ocr done
        ("pending", 1, "approve"),
        # skip stage 1
        ("ocr_done", 2, "approve"),
        # ocr fail
        ("ocr_failed", 1, "approve"),
        # duplicate stage 1
        ("stage1_approved", 1, "approve"),
        # stage 1 reject
        ("stage1_rejected", 2, "approve"),
        # stage 2 reject
        ("stage2_rejected", 2, "approve"),
        # duplicate stage 2
        ("stage2_approved", 2, "approve"),
    ],
)
def test_invalid_review(
    monkeypatch,
    current_status,
    stage,
    decision,
):
    monkeypatch.setattr(
        review_service,
        "find_case_by_id",
        Mock(return_value={
            "_id": "test-case",
            "status": current_status,
        }),
    )
    update_status = Mock()
    monkeypatch.setattr(
        review_service, "update_review_status", update_status
    )

    with pytest.raises(InvalidTransitionError):
        review_service.review_case(
            "test-case", stage, decision
        )

    update_status.assert_not_called()

# test for case do not exist
def test_missing_case(monkeypatch):
    monkeypatch.setattr(
        review_service,
        "find_case_by_id",
        Mock(return_value=None),
    )
    update_status = Mock()
    monkeypatch.setattr(
        review_service, "update_review_status", update_status
    )

    result = review_service.review_case(
        "missing", 1, "approve"
    )

    assert result is None
    update_status.assert_not_called()

# test for concurrent conflict
def test_concurrent_status_change(monkeypatch):
    monkeypatch.setattr(
        review_service,
        "find_case_by_id",
        Mock(return_value={
            "_id": "test-case",
            "status": "ocr_done",
        }),
    )
    update_status = Mock(return_value=False)
    monkeypatch.setattr(
        review_service, "update_review_status", update_status
    )

    with pytest.raises(
        InvalidTransitionError,
        match="Case status changed",
    ):
        review_service.review_case(
            "test-case", 1, "approve"
        )

    update_status.assert_called_once()