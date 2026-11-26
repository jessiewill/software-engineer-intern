"""HTTP endpoints for batch uploads."""
from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from starlette.concurrency import run_in_threadpool

from app.services import batches_service

router = APIRouter(prefix="/api/batches", tags=["batches"])

@router.post("")
async def create_batch(file: UploadFile = File(...)):
    content = await file.read()
    try:
        return await run_in_threadpool(
            batches_service.create_batch, content, file.filename,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

@router.get("/{batch_id}")
def get_batch(batch_id: str):
    batch = batches_service.get_batch(batch_id)

    if batch is None:
        raise HTTPException(
            status_code=404,
            detail="Batch not found",
        )

    return batch

@router.get(
    "/{batch_id}/cases",
    responses={
        400: {"description": "Invalid case status"},
        404: {"description": "Batch not found"},
    },
)
def get_batch_cases(
    batch_id: str,
    status: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
):
    try:
        result = batches_service.get_batch_cases(
            batch_id,
            status,
            page,
            page_size,
        )
    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error

    if result is None:
        raise HTTPException(
            status_code=404,
            detail="Batch not found",
        )

    return result
