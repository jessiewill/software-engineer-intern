from unittest.mock import Mock

from fastapi.testclient import TestClient

from app.main import app
from app.routers import batches


def test_process_existing_batch(monkeypatch):
    get_batch = Mock(
        return_value={
            "batch_id": "batch-1",
            "status_counts": {"pending": 2},
        }
    )
    process = Mock()

    monkeypatch.setattr(
        batches.batches_service, "get_batch", get_batch
    )
    monkeypatch.setattr(
        batches.ocr_service, "process_batch", process
    )

    with TestClient(app) as client:
        response = client.post(
            "/api/batches/batch-1/process"
        )

    assert response.status_code == 202
    assert response.json()["batch_id"] == "batch-1"
    assert response.json()["status_counts"]["pending"] == 2
    process.assert_called_once_with("batch-1")


def test_process_missing_batch(monkeypatch):
    process = Mock()

    monkeypatch.setattr(
        batches.batches_service,
        "get_batch",
        Mock(return_value=None),
    )
    monkeypatch.setattr(
        batches.ocr_service, "process_batch", process
    )

    with TestClient(app) as client:
        response = client.post(
            "/api/batches/missing/process"
        )

    assert response.status_code == 404
    process.assert_not_called()