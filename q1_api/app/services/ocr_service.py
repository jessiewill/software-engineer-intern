"""Background OCR workflow for a batch."""

import logging
from datetime import datetime, timezone

from app.clients.ocr_client import OcrClient, OcrError
from app.repositories.case_repository import (
    find_pending_cases,
    save_ocr_result,
)

logger = logging.getLogger(__name__)


def process_batch(batch_id: str) -> None:
    client = OcrClient()

    try:
        cases = find_pending_cases(batch_id)

        for case in cases:
            try:
                result = client.parse(
                    case_id=case["_id"],
                    image_ref=case["image_ref"],
                )
            except OcrError as exc:
                save_ocr_result(
                    case_id=case["_id"],
                    status="ocr_failed",
                    fields=None,
                    error=exc.reason,
                    attempts=exc.attempts,
                    completed_at=datetime.now(timezone.utc),
                )
            else:
                save_ocr_result(
                    case_id=case["_id"],
                    status="ocr_done",
                    fields=result["fields"],
                    error=None,
                    attempts=result["attempts"],
                    completed_at=datetime.now(timezone.utc),
                )
    except Exception:
        logger.exception(
            "Background OCR stopped for batch %s; "
            "remaining pending cases can be processed again",
            batch_id,
        )
        raise
    finally:
        client.close()