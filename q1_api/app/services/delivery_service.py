"""Deliver a persisted export and retain its receipt."""

from datetime import datetime, timezone

from app.clients.onboarding_client import (
    DeliveryError,
    deliver_export,
)
from app.repositories import export_repository


def export_status(document: dict) -> dict:
    return {
        "export_id": document["_id"],
        "batch_id": document["batch_id"],
        "filename": document["filename"],
        "case_count": document["case_count"],
        "sha256": document["sha256"],
        "idempotency_key": document["idempotency_key"],
        "delivery_status": document["delivery_status"],
        "delivery_error": document.get("delivery_error"),
        "receipt": document.get("receipt"),
    }


def deliver(batch_id: str, export_id: str) -> dict | None:
    document = export_repository.find_export(
        batch_id,
        export_id,
    )

    if document is None:
        return None

    if document["delivery_status"] == "delivered":
        return export_status(document)

    try:
        receipt = deliver_export(document)
    except DeliveryError as exc:
        export_repository.save_delivery_error(
            export_id,
            str(exc),
        )
    else:
        export_repository.save_delivery_receipt(
            export_id,
            receipt,
            datetime.now(timezone.utc),
        )

    current = export_repository.find_export(
        batch_id,
        export_id,
    )

    if current is None:
        raise RuntimeError("Export disappeared during delivery")

    return export_status(current)