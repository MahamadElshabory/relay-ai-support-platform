
from datetime import datetime, timezone
from decimal import Decimal
from typing import Literal

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
)
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.api.dependencies import (
    TenantContext,
    get_tenant_context,
)
from app.db.session import get_db
from app.models.approval_request import ApprovalRequest
from app.models.approval_reviewer import ApprovalReviewer
from app.services.agent.refund_execution import (
    execute_simulated_refund,
    RefundReviewerRequired,
    RefundApprovalNotFound,
    RefundNotExecutable,
)


router = APIRouter(
    prefix="/approvals",
    tags=["approvals"],
)


class ApprovalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    order_id: str
    amount: Decimal
    currency: str
    reason: str

    status: str
    requested_by_user_id: str
    decided_by_user_id: str | None

    decided_at: datetime | None
    executed_at: datetime | None


def require_reviewer(
    db: Session,
    ctx: TenantContext,
) -> None:
    grant = (
        db.query(ApprovalReviewer)
        .filter(
            ApprovalReviewer.tenant_id == ctx.tenant_id,
            ApprovalReviewer.user_id == ctx.user_id,
        )
        .first()
    )

    if grant is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Reviewer permission required",
        )


@router.get("", response_model=list[ApprovalOut])
def list_pending_approvals(db: Session = Depends(get_db), ctx: TenantContext = Depends(get_tenant_context)):
    
    require_reviewer(db, ctx)

    return (
        db.query(ApprovalRequest)
        .filter(
            ApprovalRequest.tenant_id == ctx.tenant_id,
            ApprovalRequest.status == "pending",
        )
        .order_by(
            ApprovalRequest.created_at.asc(),
            ApprovalRequest.id.asc(),
        )
        .all()
    )


def decide_approval(
    *,
    approval_id: str,
    decision: Literal["approved", "rejected"],
    db: Session,
    ctx: TenantContext,
) -> ApprovalRequest:

    require_reviewer(db, ctx)

    # Row lock prevents simultaneous reviewers from
    # successfully deciding the same pending request.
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
        raise HTTPException(
            status_code=404,
            detail="Approval request not found",
        )

    # The requester cannot approve or reject
    # their own refund request.
    if approval.requested_by_user_id == ctx.user_id:
        raise HTTPException(
            status_code=403,
            detail="Cannot decide your own request",
        )

    if approval.status != "pending":
        raise HTTPException(
            status_code=409,
            detail="Approval already decided",
        )

    approval.status = decision
    approval.decided_by_user_id = ctx.user_id
    approval.decided_at = datetime.now(timezone.utc)

    # IMPORTANT:
    # No payment provider call.
    # Do not set executed_at here.

    try:
        db.commit()
        db.refresh(approval)
    except Exception:
        db.rollback()
        raise

    return approval


@router.post(
    "/{approval_id}/approve",
    response_model=ApprovalOut,
)
def approve_refund(
    approval_id: str,
    db: Session = Depends(get_db),
    ctx: TenantContext = Depends(get_tenant_context),
):
    return decide_approval(
        approval_id=approval_id,
        decision="approved",
        db=db,
        ctx=ctx,
    )


@router.post(
    "/{approval_id}/reject",
    response_model=ApprovalOut,
)
def reject_refund(
    approval_id: str,
    db: Session = Depends(get_db),
    ctx: TenantContext = Depends(get_tenant_context),
):
    return decide_approval(
        approval_id=approval_id,
        decision="rejected",
        db=db,
        ctx=ctx,
    )




class SimulatedRefundOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    approval_request_id: str
    amount: Decimal
    currency: str
    simulation_reference: str
    created_at: datetime


@router.post(
    "/{approval_id}/execute",
    response_model=SimulatedRefundOut,
)
def execute_approved_refund(
    approval_id: str,
    db: Session = Depends(get_db),
    ctx: TenantContext = Depends(get_tenant_context),
):
    try:
        return execute_simulated_refund(
            db=db,
            ctx=ctx,
            approval_id=approval_id,
        )

    except RefundReviewerRequired as exc:
        raise HTTPException(
            status_code=403,
            detail=str(exc),
        ) from exc

    except RefundApprovalNotFound as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc

    except RefundNotExecutable as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc
