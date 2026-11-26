from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import review_service


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client

@pytest.mark.parametrize(
    "current_status, stage, decision",
    [
        ("ocr_done", 2, "approve"),
        ("ocr_failed", 1, "approve"),
        ("stage1_approved", 1, "approve"),
        ("stage1_rejected", 2, "approve"),
        ("stage2_rejected", 2, "approve"),
    ],
)
def test_invalid_transition_returns_409(
    client,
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
        review_service,
        "update_review_status",
        update_status,
    )

    response = client.post(
        "/api/cases/test-case/review",
        json={
            "stage": stage,
            "decision": decision,
        },
    )

    assert response.status_code == 409
    assert current_status in response.json()["detail"]
    update_status.assert_not_called()

@pytest.mark.parametrize(
    "payload",
    [
        {"stage": 3, "decision": "approve"},
        {"stage": 1, "decision": "accept"},
        {"decision": "approve"},
    ],
)
def test_invalid_body_returns_422(
    client,
    monkeypatch,
    payload,
):
    find_case = Mock()
    monkeypatch.setattr(
        review_service,
        "find_case_by_id",
        find_case,
    )

    response = client.post(
        "/api/cases/test-case/review",
        json=payload,
    )

    assert response.status_code == 422
    find_case.assert_not_called()

def test_missing_case_returns_404(client, monkeypatch):
    monkeypatch.setattr(
        review_service,
        "find_case_by_id",
        Mock(return_value=None),
    )
    update_status = Mock()
    monkeypatch.setattr(
        review_service,
        "update_review_status",
        update_status,
    )

    response = client.post(
        "/api/cases/missing/review",
        json={"stage": 1, "decision": "approve"},
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "Case not found"}
    update_status.assert_not_called()

def test_approve_then_repeat_returns_409(
    client,
    monkeypatch,
):
    case = {
        "_id": "test-case",
        "status": "ocr_done",
    }

    def fake_find(case_id):
        return case.copy()

    def fake_update(**kwargs):
        if case["status"] != kwargs["expected_status"]:
            return False

        case["status"] = kwargs["target_status"]
        return True

    update_status = Mock(side_effect=fake_update)

    monkeypatch.setattr(
        review_service,
        "find_case_by_id",
        fake_find,
    )
    monkeypatch.setattr(
        review_service,
        "update_review_status",
        update_status,
    )

    first = client.post(
        "/api/cases/test-case/review",
        json={"stage": 1, "decision": "approve"},
    )

    assert first.status_code == 200
    assert first.json()["previous_status"] == "ocr_done"
    assert first.json()["status"] == "stage1_approved"
    assert case["status"] == "stage1_approved"

    repeated = client.post(
        "/api/cases/test-case/review",
        json={"stage": 1, "decision": "approve"},
    )

    assert repeated.status_code == 409
    assert case["status"] == "stage1_approved"
    assert update_status.call_count == 1