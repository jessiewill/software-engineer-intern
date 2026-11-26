from copy import deepcopy
from pathlib import Path
from unittest.mock import MagicMock, Mock

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.repositories import batch_repository, case_repository
from app.services import batches_service, review_service


@pytest.fixture
def import_env(monkeypatch):
    batches = {}
    cases = {}

    batch_collection = Mock()
    case_collection = Mock()

    def save_batch(document, session):
        batches[document["_id"]] = deepcopy(document)

    def save_cases(documents, session):
        for document in documents:
            cases[document["_id"]] = deepcopy(document)

    batch_collection.insert_one.side_effect = save_batch
    case_collection.insert_many.side_effect = save_cases

    session = MagicMock()
    session.__enter__.return_value = session
    session.with_transaction.side_effect = (
        lambda callback: callback(session)
    )

    mongo_client = Mock()
    mongo_client.start_session.return_value = session

    monkeypatch.setattr(
        batches_service, "mongo_client", mongo_client
    )
    monkeypatch.setattr(
        batch_repository,
        "batches_collection",
        batch_collection,
    )
    monkeypatch.setattr(
        case_repository,
        "cases_collection",
        case_collection,
    )

    return batches, cases, mongo_client

SAMPLE_CSV = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "account_applications.csv"
)


def test_import_sample_csv(import_env):
    batches, cases, _ = import_env

    with TestClient(app) as client:
        response = client.post(
            "/api/batches",
            files={
                "file": (
                    "account_applications.csv",
                    SAMPLE_CSV.read_bytes(),
                    "text/csv",
                )
            },
        )

    assert response.status_code == 200
    result = response.json()

    assert result["total_rows"] == 50
    assert result["accepted_count"] == 43
    assert result["rejected_count"] == 7

    rejected = {
        item["row"]: item
        for item in result["rejected_rows"]
    }

    assert set(rejected) == {6, 13, 18, 19, 28, 41, 48}

    for row in (6, 19, 28):
        assert "invalid date" in rejected[row]["reason"]
        assert "dob" in rejected[row]["reason"]

    for row in (13, 41):
        assert rejected[row]["reason"] == (
            "applicant_name is required"
        )

    for row in (18, 48):
        assert "duplicate case_ref" in rejected[row]["reason"]

    batch_id = result["batch_id"]

    assert len(batches) == 1
    assert batches[batch_id]["accepted_count"] == 43
    assert len(cases) == 43
    assert all(
        case["batch_id"] == batch_id
        and case["status"] == "pending"
        for case in cases.values()
    )

@pytest.mark.parametrize(
    "content, expected_message",
    [
        (
            b"case_ref\nexample\n",
            "missing CSV columns",
        ),
        (
            b"\xff",
            "CSV must use UTF-8 encoding",
        ),
        (
            b"case_ref,applicant_name,id_number,"
            b"dob,issue_date,image_ref\n"
            b'"unterminated',
            "invalid CSV",
        ),
    ],
)
def test_invalid_csv_returns_400(
    import_env,
    content,
    expected_message,
):
    batches, cases, mongo_client = import_env

    with TestClient(app) as client:
        response = client.post(
            "/api/batches",
            files={
                "file": ("bad.csv", content, "text/csv")
            },
        )

    assert response.status_code == 400
    assert expected_message in response.json()["detail"]
    assert batches == {}
    assert cases == {}
    mongo_client.start_session.assert_not_called()

def test_upload_then_two_stage_review(
    import_env,
    monkeypatch,
):
    _, cases, _ = import_env

    def find_case(case_id):
        case = cases.get(case_id)
        return deepcopy(case) if case is not None else None

    def update_status(**kwargs):
        case = cases.get(kwargs["case_id"])

        if (
            case is None
            or case["status"] != kwargs["expected_status"]
        ):
            return False

        case["status"] = kwargs["target_status"]
        return True

    monkeypatch.setattr(
        review_service, "find_case_by_id", find_case
    )
    monkeypatch.setattr(
        review_service, "update_review_status", update_status
    )

    content = (
        "case_ref,applicant_name,id_number,"
        "dob,issue_date,image_ref\n"
        "TEST-001,Test Applicant,TEST-ID-001,"
        "1990-01-01,2020-01-01,id_scan_001.jpg\n"
    ).encode("utf-8")

    with TestClient(app) as client:
        uploaded = client.post(
            "/api/batches",
            files={
                "file": ("one.csv", content, "text/csv")
            },
        )

        assert uploaded.status_code == 200
        assert uploaded.json()["accepted_count"] == 1
        assert len(cases) == 1

        case_id = next(iter(cases))
        assert cases[case_id]["status"] == "pending"

        # 仅准备审核前提，不代表调用或测试了 OCR。
        cases[case_id]["status"] = "ocr_done"

        stage1 = client.post(
            f"/api/cases/{case_id}/review",
            json={"stage": 1, "decision": "approve"},
        )

        assert stage1.status_code == 200
        assert stage1.json()["previous_status"] == "ocr_done"
        assert cases[case_id]["status"] == "stage1_approved"

        stage2 = client.post(
            f"/api/cases/{case_id}/review",
            json={"stage": 2, "decision": "approve"},
        )

        assert stage2.status_code == 200
        assert stage2.json()["previous_status"] == (
            "stage1_approved"
        )
        assert cases[case_id]["status"] == "stage2_approved"
