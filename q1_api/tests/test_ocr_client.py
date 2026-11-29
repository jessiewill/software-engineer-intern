from unittest.mock import Mock

import httpx
import pytest

from app.clients import ocr_client


@pytest.fixture
def client_env(monkeypatch):
    http = Mock()
    sleep = Mock()

    monkeypatch.setattr(
        ocr_client.httpx, "Client", Mock(return_value=http)
    )
    monkeypatch.setattr(ocr_client.time, "sleep", sleep)

    client = ocr_client.OcrClient()

    try:
        yield client, http, sleep
    finally:
        client.close()


def test_retry_then_success(client_env):
    client, http, sleep = client_env
    fields = {"id_number": "TEST-ID-123"}

    http.post.side_effect = [
        httpx.Response(500),
        httpx.Response(200, json=fields),
    ]

    result = client.parse("case-1", "scan.jpg")

    assert result == {"fields": fields, "attempts": 2}
    assert http.post.call_count == 2
    sleep.assert_called_once_with(0.5)

    assert http.post.call_args.kwargs["json"] == {
        "case_id": "case-1",
        "image_ref": "scan.jpg",
    }


def test_unreadable_is_not_retried(client_env):
    client, http, sleep = client_env

    http.post.return_value = httpx.Response(
        422,
        json={"error": "scan quality too poor"},
    )

    with pytest.raises(ocr_client.OcrError) as caught:
        client.parse("case-1", "badscan.jpg")

    assert caught.value.reason == "scan quality too poor"
    assert caught.value.attempts == 1
    assert http.post.call_count == 1
    sleep.assert_not_called()


@pytest.mark.parametrize(
    "failure, expected_reason",
    [
        (
            httpx.ReadTimeout("test timeout"),
            "timed out",
        ),
        (
            httpx.ConnectError("test connection failure"),
            "Could not connect",
        ),
        (
            httpx.Response(500),
            "HTTP 500",
        ),
    ],
)
def test_retry_exhaustion(
    client_env,
    failure,
    expected_reason,
):
    client, http, sleep = client_env
    http.post.side_effect = [failure, failure, failure]

    with pytest.raises(ocr_client.OcrError) as caught:
        client.parse("case-1", "scan.jpg")

    assert caught.value.attempts == 3
    assert expected_reason in caught.value.reason
    assert "exhausted 3 attempts" in caught.value.reason
    assert http.post.call_count == 3

    assert [
        call.args[0] for call in sleep.call_args_list
    ] == [0.5, 1.0]


def test_bad_request_is_not_retried(client_env):
    client, http, sleep = client_env
    http.post.return_value = httpx.Response(400)

    with pytest.raises(ocr_client.OcrError) as caught:
        client.parse("case-1", "scan.jpg")

    assert caught.value.attempts == 1
    assert "HTTP 400" in caught.value.reason
    assert http.post.call_count == 1
    sleep.assert_not_called()