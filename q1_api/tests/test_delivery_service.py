from copy import deepcopy
from unittest.mock import Mock

import pytest

from app.clients.onboarding_client import DeliveryError
from app.services import delivery_service


@pytest.fixture
def service_env(monkeypatch):
    document = {
        "_id": "export-1",
        "batch_id": "batch-1",
        "filename": "export-1.csv",
        "case_count": 1,
        "sha256": "test-hash",
        "idempotency_key": "export:1",
        "delivery_status": "pending",
        "receipt": None,
        "content": "case_ref\nTEST-001\n",
    }
    send = Mock()
    repository = Mock()

    repository.find_export.side_effect = (
        lambda *args: deepcopy(document)
    )

    def save_receipt(export_id, receipt, delivered_at):
        document.update({
            "delivery_status": "delivered",
            "receipt": receipt,
            "delivery_error": None,
        })

    def save_error(export_id, reason):
        document.update({
            "delivery_status": "pending",
            "delivery_error": reason,
        })

    repository.save_delivery_receipt.side_effect = save_receipt
    repository.save_delivery_error.side_effect = save_error

    monkeypatch.setattr(
        delivery_service, "deliver_export", send
    )
    monkeypatch.setattr(
        delivery_service, "export_repository", repository
    )

    return document, send, repository


def test_success_saves_receipt_and_skips_repeat(service_env):
    document, send, repository = service_env
    receipt = {"delivery_id": "DLV-0001"}
    send.return_value = receipt

    first = delivery_service.deliver("batch-1", "export-1")
    second = delivery_service.deliver("batch-1", "export-1")

    assert first["delivery_status"] == "delivered"
    assert first["receipt"] == receipt
    assert second == first
    send.assert_called_once()
    repository.save_delivery_receipt.assert_called_once()
    repository.save_delivery_error.assert_not_called()


def test_failure_can_be_retried_with_same_export(service_env):
    document, send, repository = service_env
    send.side_effect = [
        DeliveryError("receipt unknown"),
        {"delivery_id": "DLV-0001"},
    ]

    first = delivery_service.deliver("batch-1", "export-1")
    second = delivery_service.deliver("batch-1", "export-1")

    assert first["delivery_status"] == "pending"
    assert first["delivery_error"] == "receipt unknown"
    assert second["delivery_status"] == "delivered"
    assert second["delivery_error"] is None

    sent_documents = [
        call.args[0] for call in send.call_args_list
    ]
    assert (
        sent_documents[0]["idempotency_key"]
        == sent_documents[1]["idempotency_key"]
    )
    assert (
        sent_documents[0]["content"]
        == sent_documents[1]["content"]
    )


def test_missing_export_does_not_send(service_env):
    _, send, repository = service_env
    repository.find_export.side_effect = None
    repository.find_export.return_value = None

    result = delivery_service.deliver("batch-1", "missing")

    assert result is None
    send.assert_not_called()