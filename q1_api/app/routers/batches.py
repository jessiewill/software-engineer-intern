"""HTTP endpoints for batch uploads."""
from fastapi import APIRouter, File, HTTPException, Query, UploadFile, BackgroundTasks
from starlette.concurrency import run_in_threadpool
from app.services import batches_service, ocr_service
from fastapi.responses import Response
from app.services import export_service
from app.services import delivery_service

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

@router.post("/{batch_id}/process", status_code=202)
def process_batch(
    batch_id: str,
    background_tasks: BackgroundTasks,
):
    batch = batches_service.get_batch(batch_id)

    if batch is None:
        raise HTTPException(
            status_code=404,
            detail="Batch not found",
        )

    background_tasks.add_task(
        ocr_service.process_batch,
        batch_id,
    )

    return {
        "batch_id": batch_id,
        "message": "OCR processing scheduled",
        "status_counts": batch["status_counts"],
    }

@router.post("/{batch_id}/export", status_code=201)
def create_export(batch_id: str):
    try:
        result = export_service.create_export(batch_id)
    except export_service.NoApprovedCasesError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc

    if result is None:
        raise HTTPException(
            status_code=404,
            detail="Batch not found",
        )

    return delivery_service.deliver(
        batch_id,
        result["export_id"],
    )


@router.get("/{batch_id}/exports/{export_id}/download")
def download_export(batch_id: str, export_id: str):
    document = export_service.get_export(
        batch_id,
        export_id,
    )

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Export not found",
        )

    return Response(
        content=document["content"].encode("utf-8"),
        media_type="text/csv",
        headers={
            "Content-Disposition": (
                f'attachment; filename="{document["filename"]}"'
            )
        },
    )

@router.post("/{batch_id}/exports/{export_id}/deliver")
def deliver_export(batch_id: str, export_id: str):
    result = delivery_service.deliver(batch_id, export_id)

    if result is None:
        raise HTTPException(
            status_code=404,
            detail="Export not found",
        )

    return result


@router.get("/{batch_id}/exports/{export_id}")
def get_export_status(batch_id: str, export_id: str):
    document = export_service.get_export(batch_id, export_id)

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Export not found",
        )

    return delivery_service.export_status(document)
