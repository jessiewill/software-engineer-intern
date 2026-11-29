from unittest.mock import Mock

import pytest

from app.clients.ocr_client import OcrError
from app.services import ocr_service


@pytest.fixture
def service_env(monkeypatch):
    client = Mock()
    find_pending = Mock()
    save_result = Mock(return_value=True)

    monkeypatch.setattr(
        ocr_service, "OcrClient", Mock(return_value=client)
    )
    monkeypatch.setattr(
        ocr_service, "find_pending_cases", find_pending
    )
    monkeypatch.setattr(
        ocr_service, "save_ocr_result", save_result
    )

    return client, find_pending, save_result


def test_failed_case_does_not_stop_next_case(service_env):
    client, find_pending, save_result = service_env

    find_pending.return_value = [
        {"_id": "case-1", "image_ref": "badscan.jpg"},
        {"_id": "case-2", "image_ref": "scan.jpg"},
    ]
    fields = {"id_number": "TEST-ID-123"}

    client.parse.side_effect = [
        OcrError("unreadable scan", 1),
        {"fields": fields, "attempts": 2},
    ]

    ocr_service.process_batch("batch-1")

    find_pending.assert_called_once_with("batch-1")
    assert client.parse.call_count == 2

    saved = [
        call.kwargs for call in save_result.call_args_list
    ]
    assert len(saved) == 2

    assert saved[0]["case_id"] == "case-1"
    assert saved[0]["status"] == "ocr_failed"
    assert saved[0]["fields"] is None
    assert saved[0]["error"] == "unreadable scan"
    assert saved[0]["attempts"] == 1

    assert saved[1]["case_id"] == "case-2"
    assert saved[1]["status"] == "ocr_done"
    assert saved[1]["fields"] == fields
    assert saved[1]["error"] is None
    assert saved[1]["attempts"] == 2

    assert all(
        item["completed_at"].utcoffset().total_seconds() == 0
        for item in saved
    )
    client.close.assert_called_once()


def test_no_pending_cases_makes_no_ocr_requests(service_env):
    client, find_pending, save_result = service_env
    find_pending.return_value = []

    ocr_service.process_batch("batch-1")

    client.parse.assert_not_called()
    save_result.assert_not_called()
    client.close.assert_called_once()


def test_database_failure_stops_task_and_closes_client(
    service_env,
):
    client, find_pending, save_result = service_env

    find_pending.return_value = [
        {"_id": "case-1", "image_ref": "scan-1.jpg"},
        {"_id": "case-2", "image_ref": "scan-2.jpg"},
    ]
    client.parse.return_value = {
        "fields": {"id_number": "TEST-ID-123"},
        "attempts": 1,
    }
    save_result.side_effect = RuntimeError(
        "database unavailable"
    )

    with pytest.raises(
        RuntimeError,
        match="database unavailable",
    ):
        ocr_service.process_batch("batch-1")

    assert client.parse.call_count == 1
    client.close.assert_called_once()