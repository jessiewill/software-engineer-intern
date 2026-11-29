"""Case database operations."""
from app.database import cases_collection
from datetime import datetime


def insert_cases(cases: list[dict], session):
    if cases:
        cases_collection.insert_many(cases, session=session)

def count_cases_by_status(batch_id: str) -> dict[str, int]:
    results = cases_collection.aggregate([
        {"$match": {"batch_id": batch_id}},
        {"$group": {"_id": "$status", "count": {"$sum": 1}}},
    ])

    return {
        item["_id"]: item["count"]
        for item in results
    }

def list_cases(
    batch_id: str,
    status: str | None,
    page: int,
    page_size: int,
) -> tuple[list[dict], int]:
    query = {"batch_id": batch_id}

    if status is not None:
        query["status"] = status

    total = cases_collection.count_documents(query)

    cases = list(
        cases_collection.find(query)
        .sort("_id", 1)
        .skip((page - 1) * page_size)
        .limit(page_size)
    )

    return cases, total

def find_case_by_id(case_id: str) -> dict | None:
    return cases_collection.find_one({"_id": case_id})


def update_review_status(
    case_id: str,
    expected_status: str,
    target_status: str,
    stage: int,
    decision: str,
    reviewed_at: datetime,
) -> bool:
    result = cases_collection.update_one(
        {
            "_id": case_id,
            "status": expected_status,
        },
        {
            "$set": {
                "status": target_status,
                "updated_at": reviewed_at,
                f"stage{stage}_review": {
                    "decision": decision,
                    "reviewed_at": reviewed_at,
                },
            }
        },
    )

    return result.modified_count == 1

def find_pending_cases(batch_id: str) -> list[dict]:
    return list(
        cases_collection.find(
            {
                "batch_id": batch_id,
                "status": "pending",
            }
        ).sort("_id", 1)
    )


def save_ocr_result(
    case_id: str,
    status: str,
    fields: dict | None,
    error: str | None,
    attempts: int,
    completed_at: datetime,
) -> bool:
    result = cases_collection.update_one(
        {
            "_id": case_id,
            "status": "pending",
        },
        {
            "$set": {
                "status": status,
                "ocr_fields": fields,
                "ocr_error": error,
                "ocr_attempts": attempts,
                "ocr_completed_at": completed_at,
                "updated_at": completed_at,
            }
        },
    )

    return result.modified_count == 1
