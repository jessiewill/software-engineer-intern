"""Batch database operations."""
from app.database import batches_collection


def insert_batch(batch: dict, session):
    batches_collection.insert_one(batch, session=session)

def find_batch_by_id(batch_id: str) -> dict | None:
    return batches_collection.find_one({"_id": batch_id})