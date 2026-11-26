CASE_STATUSES = (
    "pending",
    "ocr_done",
    "ocr_failed",
    "stage1_approved",
    "stage1_rejected",
    "stage2_approved",
    "stage2_rejected",
    "exported",
)

REVIEW_TRANSITIONS = {
    # current status + check stage + decision
    ("ocr_done", 1, "approve"): "stage1_approved",
    ("ocr_done", 1, "reject"): "stage1_rejected",
    ("stage1_approved", 2, "approve"): "stage2_approved",
    ("stage1_approved", 2, "reject"): "stage2_rejected",
}


class InvalidTransitionError(ValueError):
    pass


def get_review_target(
    current_status: str,
    stage: int,
    decision: str,
) -> str:
    target = REVIEW_TRANSITIONS.get(
        (current_status, stage, decision)
    )

    if target is None:
        raise InvalidTransitionError(
            f"Cannot apply stage {stage} {decision} "
            f"to case in status '{current_status}'"
        )

    return target