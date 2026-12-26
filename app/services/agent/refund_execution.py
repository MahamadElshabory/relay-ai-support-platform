
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy.orm import Session

from app.api.dependencies import TenantContext
from app.models.approval_request import ApprovalRequest
from app.models.approval_reviewer import ApprovalReviewer
from app.models.simulated_refund import SimulatedRefund


class RefundReviewerRequired(PermissionError):
    pass


class RefundApprovalNotFound(LookupError):
    pass


class RefundNotExecutable(ValueError):
    pass


def execute_simulated_refund(
    *,
    db: Session,
    ctx: TenantContext,
    approval_id: str,
) -> SimulatedRefund:

    # Authorization is enforced inside the service,
    # not only by the API endpoint.
    reviewer = (
        db.query(ApprovalReviewer)
        .filter(
            ApprovalReviewer.tenant_id == ctx.tenant_id,
            ApprovalReviewer.user_id == ctx.user_id,
        )
        .first()
    )

    if reviewer is None:
        raise RefundReviewerRequired(
            "Reviewer permission required"
        )

    # PostgreSQL locks this request until commit.
    approval = (
        db.query(ApprovalRequest)
        .filter(
            ApprovalRequest.id == approval_id,
            ApprovalRequest.tenant_id == ctx.tenant_id,
        )
        .with_for_update()
        .first()
    )

    if approval is None:
        raise RefundApprovalNotFound(
            "Approval request not found"
        )

    if approval.requested_by_user_id == ctx.user_id:
        raise RefundReviewerRequired(
            "Cannot execute your own refund request"
        )

    # Idempotency: if already executed, return the
    # original receipt instead of creating another.
    if approval.status == "executed":
        existing = (
            db.query(SimulatedRefund)
            .filter(
                SimulatedRefund.approval_request_id
                == approval.id,
                SimulatedRefund.tenant_id
                == ctx.tenant_id,
            )
            .one_or_none()
        )

        if existing is None:
            raise RuntimeError(
                "Executed refund has no receipt"
            )

        return existing

    # Neither pending nor rejected requests can execute.
    if approval.status != "approved":
        raise RefundNotExecutable(
            "Refund must be approved before execution"
        )

    if (
        approval.decided_by_user_id is None
        or approval.decided_at is None
    ):
        raise RefundNotExecutable(
            "Approval decision is incomplete"
        )

    receipt = SimulatedRefund(
        tenant_id=ctx.tenant_id,
        approval_request_id=approval.id,
        amount=approval.amount,
        currency=approval.currency,
        simulation_reference=(
            f"sim_{uuid4().hex}"
        ),
    )

    # The receipt and status change share one
    # database transaction.
    db.add(receipt)
    approval.status = "executed"
    approval.executed_at = datetime.now(timezone.utc)

    try:
        db.commit()
        db.refresh(receipt)
    except Exception:
        db.rollback()
        raise

    return receipt
