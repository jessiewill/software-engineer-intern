from copy import deepcopy
from unittest.mock import MagicMock, Mock

import httpx
import pytest

from app.clients import onboarding_client


@pytest.fixture
def delivery_env(monkeypatch):
    document = {
        "content": "case_ref\nTEST-001\n",
        "filename": "export-1.csv",
        "idempotency_key": "export:1",
        "sha256": "test-hash",
    }
    receipt = {
        "delivery_id": "DLV-0001",
        "idempotency_key": "export:1",
        "file_name": "export-1.csv",
        "sha256": "test-hash",
        "ingested_at": 123,
        "attempts": 2,
        "deduplicated": True,
    }

    http = Mock()
    context = MagicMock()
    context.__enter__.return_value = http
    sleep = Mock()

    monkeypatch.setattr(
        onboarding_client.httpx,
        "Client",
        Mock(return_value=context),
    )
    monkeypatch.setattr(
        onboarding_client.time,
        "sleep",
        sleep,
    )

    return document, receipt, http, sleep


def test_timeout_retry_keeps_same_key_and_content(delivery_env):
    document, receipt, http, sleep = delivery_env
    http.post.side_effect = [
        httpx.ReadTimeout("response lost"),
        httpx.Response(200, json=receipt),
    ]

    result = onboarding_client.deliver_export(document)

    assert result == receipt
    assert http.post.call_count == 2
    sleep.assert_called_once_with(0.5)

    for call in http.post.call_args_list:
        assert call.kwargs["content"] == (
            document["content"].encode("utf-8")
        )
        assert call.kwargs["headers"]["Idempotency-Key"] == (
            document["idempotency_key"]
        )
        assert call.kwargs["headers"]["X-File-Name"] == (
            document["filename"]
        )


@pytest.mark.parametrize(
    "field",
    ["sha256", "idempotency_key", "file_name"],
)
def test_mismatched_receipt_is_rejected(delivery_env, field):
    document, receipt, http, sleep = delivery_env
    receipt = deepcopy(receipt)
    receipt[field] = "wrong-value"
    http.post.return_value = httpx.Response(200, json=receipt)

    with pytest.raises(
        onboarding_client.DeliveryError,
        match="mismatched",
    ):
        onboarding_client.deliver_export(document)

    assert http.post.call_count == 1
    sleep.assert_not_called()


def test_500_retries_are_bounded(delivery_env):
    document, _, http, sleep = delivery_env
    http.post.return_value = httpx.Response(500)

    with pytest.raises(
        onboarding_client.DeliveryError,
        match="exhausted 3 attempts",
    ):
        onboarding_client.deliver_export(document)

    assert http.post.call_count == 3
    assert [
        call.args[0] for call in sleep.call_args_list
    ] == [0.5, 1.0]


def test_400_is_not_retried(delivery_env):
    document, _, http, sleep = delivery_env
    http.post.return_value = httpx.Response(400)

    with pytest.raises(
        onboarding_client.DeliveryError,
        match="HTTP 400",
    ):
        onboarding_client.deliver_export(document)

    assert http.post.call_count == 1
    sleep.assert_not_called()