"""Batch import workflow and transaction boundary."""
from datetime import datetime, timezone
from uuid import uuid4

from app.database import mongo_client
from app.repositories.batch_repository import insert_batch
from app.repositories.case_repository import insert_cases
from app.validation import parse_csv, validate_rows
from app.repositories.batch_repository import find_batch_by_id
from app.repositories.case_repository import count_cases_by_status
from app.repositories.case_repository import list_cases
from app.transitions import CASE_STATUSES

def create_batch(content: bytes, filename: str | None) -> dict:
    # 1. import csv
    rows = parse_csv(content)
    # 2. check fields
    accepted_rows, rejected_rows = validate_rows(rows)
    # 3. create batch
    batch_id = str(uuid4())
    batch = {
        "_id": batch_id,
        "filename": filename,
        "created_at": datetime.now(timezone.utc),
        "total_rows": len(rows),
        "accepted_count": len(accepted_rows),
        "rejected_count": len(rejected_rows),
        "rejected_rows": rejected_rows,
    }
    # 4. create case
    cases = []
    for row in accepted_rows:
        case = {
            **row,
            "_id": str(uuid4()),
            "batch_id": batch_id,
            "status": "pending",
            "created_at": batch["created_at"],
        }
        cases.append(case)
    # 5. save batch and cases
    def save_batch_and_cases(session):
        insert_batch(batch, session)
        insert_cases(cases, session)

    with mongo_client.start_session() as session:
        session.with_transaction(save_batch_and_cases)

    return {
        "batch_id": batch_id,
        "filename": batch["filename"],
        "total_rows": batch["total_rows"],
        "accepted_count": batch["accepted_count"],
        "rejected_count": batch["rejected_count"],
        "rejected_rows": batch["rejected_rows"],
    }

def get_batch(batch_id: str) -> dict | None:
    batch = find_batch_by_id(batch_id)

    if batch is None:
        return None

    status_counts = dict.fromkeys(CASE_STATUSES, 0)
    status_counts.update(count_cases_by_status(batch_id))

    return {
        "batch_id": batch["_id"],
        "filename": batch["filename"],
        "created_at": batch["created_at"],
        "total_rows": batch["total_rows"],
        "accepted_count": batch["accepted_count"],
        "rejected_count": batch["rejected_count"],
        "rejected_rows": batch["rejected_rows"],
        "status_counts": status_counts,
    }

def get_batch_cases(
    batch_id: str,
    status: str | None,
    page: int,
    page_size: int,
) -> dict | None:
    batch = find_batch_by_id(batch_id)

    if batch is None:
        return None

    if status is not None and status not in CASE_STATUSES:
        raise ValueError("Invalid case status")

    cases, total = list_cases(
        batch_id,
        status,
        page,
        page_size,
    )

    items = []

    for case in cases:
        item = {
            key: value
            for key, value in case.items()
            if key != "_id"
        }
        item["case_id"] = case["_id"]
        items.append(item)

    return {
        "batch_id": batch_id,
        "status": status,
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": (total + page_size - 1) // page_size,
        "items": items,
    }
