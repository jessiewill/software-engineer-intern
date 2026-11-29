"""Deliver immutable exports to the onboarding service."""

import os
import time

import httpx


class DeliveryError(Exception):
    pass


def deliver_export(document: dict) -> dict:
    url = os.getenv(
        "ONBOARDING_URL",
        "http://localhost:9200/ingest",
    )
    content = document["content"].encode("utf-8")
    headers = {
        "Content-Type": "text/csv; charset=utf-8",
        "Idempotency-Key": document["idempotency_key"],
        "X-File-Name": document["filename"],
    }
    last_reason = "Delivery failed"

    with httpx.Client(
        timeout=httpx.Timeout(3.0, connect=1.0),
        trust_env=False,
    ) as client:
        for attempt in range(1, 4):
            try:
                response = client.post(
                    url,
                    content=content,
                    headers=headers,
                )
            except httpx.TimeoutException:
                last_reason = "Delivery timed out; receipt unknown"
            except httpx.RequestError:
                last_reason = "Could not reach onboarding service"
            else:
                if response.status_code == 200:
                    try:
                        receipt = response.json()

                        if not isinstance(receipt, dict):
                            raise ValueError("Expected an object")

                        required = {
                            "delivery_id",
                            "idempotency_key",
                            "file_name",
                            "sha256",
                            "ingested_at",
                            "attempts",
                        }

                        if not required.issubset(receipt):
                            raise ValueError("Missing receipt fields")

                        if (
                            receipt["idempotency_key"] != document["idempotency_key"]
                            or receipt["sha256"] != document["sha256"]
                            or receipt["file_name"] != document["filename"]
                        ):
                            raise ValueError("Receipt does not match export")
                    except ValueError as exc:
                        raise DeliveryError(
                            "Invalid or mismatched onboarding receipt"
                        ) from exc

                    return receipt

                if response.status_code != 500:
                    raise DeliveryError(
                        f"Onboarding returned HTTP {response.status_code}"
                    )

                last_reason = "Onboarding returned HTTP 500"

            if attempt < 3:
                time.sleep(0.5 * (2 ** (attempt - 1)))

    raise DeliveryError(
        f"{last_reason}; exhausted 3 attempts"
    )