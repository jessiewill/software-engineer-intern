from datetime import datetime, timezone

from app.repositories.case_repository import (
    find_case_by_id,
    update_review_status,
)
from app.transitions import (
    InvalidTransitionError,
    get_review_target,
)


def review_case(
    case_id: str,
    stage: int,
    decision: str,
) -> dict | None:
    case = find_case_by_id(case_id)

    if case is None:
        return None

    current_status = case["status"]
    target_status = get_review_target(
        current_status,
        stage,
        decision,
    )
    reviewed_at = datetime.now(timezone.utc)

    updated = update_review_status(
        case_id=case_id,
        expected_status=current_status,
        target_status=target_status,
        stage=stage,
        decision=decision,
        reviewed_at=reviewed_at,
    )

    if not updated:
        raise InvalidTransitionError(
            "Case status changed during review; "
            "refresh the case before trying again"
        )

    return {
        "case_id": case_id,
        "previous_status": current_status,
        "status": target_status,
        "stage": stage,
        "decision": decision,
        "reviewed_at": reviewed_at,
    }