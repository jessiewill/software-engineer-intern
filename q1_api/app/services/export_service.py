"""Create and persist an immutable CSV export."""

import csv
import hashlib
import io
from datetime import datetime, timezone
from uuid import uuid4

from app.database import mongo_client
from app.repositories.batch_repository import find_batch_by_id
from app.repositories import export_repository


class NoApprovedCasesError(ValueError):
    pass


CSV_FIELDS = [
    "case_ref",
    "applicant_name",
    "id_number",
    "dob",
    "issue_date",
    "image_ref",
]


def build_csv(cases: list[dict]) -> str:
    output = io.StringIO(newline="")
    writer = csv.DictWriter(
        output,
        fieldnames=CSV_FIELDS,
        lineterminator="\n",
    )
    writer.writeheader()

    for case in cases:
        writer.writerow({
            field: case[field]
            for field in CSV_FIELDS
        })

    return output.getvalue()


def create_export(batch_id: str) -> dict | None:
    if find_batch_by_id(batch_id) is None:
        return None

    export_id = str(uuid4())
    created_at = datetime.now(timezone.utc)

    def save_export(session):
        cases = export_repository.find_approved_cases(
            batch_id,
            session,
        )

        if not cases:
            raise NoApprovedCasesError(
                "No stage2-approved cases available for export"
            )

        content = build_csv(cases)
        case_ids = [case["_id"] for case in cases]

        document = {
            "_id": export_id,
            "batch_id": batch_id,
            "filename": f"export-{export_id}.csv",
            "case_ids": case_ids,
            "case_count": len(cases),
            "content": content,
            "sha256": hashlib.sha256(
                content.encode("utf-8")
            ).hexdigest(),
            "idempotency_key": f"export:{export_id}",
            "delivery_status": "pending",
            "receipt": None,
            "created_at": created_at,
        }

        export_repository.insert_export(document, session)

        updated = export_repository.mark_cases_exported(
            case_ids=case_ids,
            export_id=export_id,
            exported_at=created_at,
            session=session,
        )

        if updated != len(case_ids):
            raise RuntimeError(
                "Case states changed during export"
            )

        return document

    with mongo_client.start_session() as session:
        document = session.with_transaction(save_export)

    return {
        "export_id": document["_id"],
        "batch_id": document["batch_id"],
        "filename": document["filename"],
        "case_count": document["case_count"],
        "sha256": document["sha256"],
        "idempotency_key": document["idempotency_key"],
        "delivery_status": document["delivery_status"],
    }


def get_export(batch_id: str, export_id: str) -> dict | None:
    return export_repository.find_export(batch_id, export_id)