"""Database operations for exports."""

from app.database import cases_collection, exports_collection


def find_approved_cases(batch_id: str, session) -> list[dict]:
    return list(
        cases_collection.find(
            {
                "batch_id": batch_id,
                "status": "stage2_approved",
            },
            session=session,
        ).sort("_id", 1)
    )


def insert_export(document: dict, session):
    exports_collection.insert_one(document, session=session)


def mark_cases_exported(
    case_ids: list[str],
    export_id: str,
    exported_at,
    session,
) -> int:
    result = cases_collection.update_many(
        {
            "_id": {"$in": case_ids},
            "status": "stage2_approved",
        },
        {
            "$set": {
                "status": "exported",
                "export_id": export_id,
                "updated_at": exported_at,
            }
        },
        session=session,
    )
    return result.modified_count


def find_export(batch_id: str, export_id: str) -> dict | None:
    return exports_collection.find_one(
        {
            "_id": export_id,
            "batch_id": batch_id,
        }
    )

def save_delivery_receipt(
    export_id: str,
    receipt: dict,
    delivered_at,
):
    exports_collection.update_one(
        {
            "_id": export_id,
            "delivery_status": {"$ne": "delivered"},
        },
        {
            "$set": {
                "delivery_status": "delivered",
                "receipt": receipt,
                "delivered_at": delivered_at,
                "delivery_error": None,
            }
        },
    )


def save_delivery_error(export_id: str, reason: str):
    exports_collection.update_one(
        {
            "_id": export_id,
            "delivery_status": {"$ne": "delivered"},
        },
        {
            "$set": {
                "delivery_status": "pending",
                "delivery_error": reason,
            }
        },
    )