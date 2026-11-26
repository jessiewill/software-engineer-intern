from fastapi import APIRouter, HTTPException

from app.schemas import ReviewRequest
from app.services import review_service
from app.transitions import InvalidTransitionError

router = APIRouter(prefix="/api/cases", tags=["cases"])


@router.post(
    "/{case_id}/review",
    responses={
        404: {"description": "Case not found"},
        409: {"description": "Invalid review transition"},
    },
)
def review_case(case_id: str, request: ReviewRequest):
    try:
        result = review_service.review_case(
            case_id,
            request.stage,
            request.decision,
        )
    except InvalidTransitionError as error:
        raise HTTPException(
            status_code=409,
            detail=str(error),
        ) from error

    if result is None:
        raise HTTPException(
            status_code=404,
            detail="Case not found",
        )

    return result