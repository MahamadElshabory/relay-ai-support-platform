
from decimal import Decimal

import pytest

from app.db.session import get_db
from app.models import User
from app.models.order import Order
from app.models.ticket import Ticket
from app.models.approval_request import ApprovalRequest
from app.models.approval_reviewer import ApprovalReviewer

from tests.conftest import user
from tests.helpers import ticket
from app.models.simulated_refund import SimulatedRefund
from datetime import datetime, timezone



@pytest.fixture
def approval_setup(client):
    headers = user(client, "approval-reviewer")
    ticket_id = ticket(client, headers)

    db_generator = client.app.dependency_overrides[get_db]()
    db = next(db_generator)

    try:
        tenant_id = db.get(Ticket, ticket_id).tenant_id

        reviewer = (
            db.query(User)
            .filter(User.tenant_id == tenant_id)
            .one()
        )

        order = Order(
            tenant_id=tenant_id,
            order_number="REF-123",
            status="delivered",
        )
        db.add(order)
        db.flush()

        approval = ApprovalRequest(
            tenant_id=tenant_id,
            order_id=order.id,
            requested_by_user_id="agent-requester",
            amount=Decimal("50.00"),
            currency="USD",
            reason="Returned product",
            status="pending",
        )

        grant = ApprovalReviewer(
            tenant_id=tenant_id,
            user_id=reviewer.id,
        )

        db.add_all([approval, grant])
        db.commit()

        yield {
            "headers": headers,
            "approval_id": approval.id,
            "tenant_id": tenant_id,
            "reviewer_id": reviewer.id,
            "db": db,
        }

    finally:
        db_generator.close()


def test_reviewer_can_list_pending_approvals(
    client,
    approval_setup,
):
    response = client.get(
        "/approvals",
        headers=approval_setup["headers"],
    )

    assert response.status_code == 200

    approvals = response.json()

    assert len(approvals) == 1
    assert approvals[0]["id"] == (
        approval_setup["approval_id"]
    )
    assert approvals[0]["status"] == "pending"


def test_reviewer_can_approve_without_execution(
    client,
    approval_setup,
):
    approval_id = approval_setup["approval_id"]

    response = client.post(
        f"/approvals/{approval_id}/approve",
        headers=approval_setup["headers"],
    )

    assert response.status_code == 200
    assert response.json()["status"] == "approved"
    assert response.json()["executed_at"] is None

    db = approval_setup["db"]
    approval = db.get(ApprovalRequest, approval_id)
    db.refresh(approval)

    assert approval.status == "approved"
    assert approval.decided_by_user_id == (
        approval_setup["reviewer_id"]
    )
    assert approval.executed_at is None

    # A repeated decision must fail.
    repeated = client.post(
        f"/approvals/{approval_id}/approve",
        headers=approval_setup["headers"],
    )
    assert repeated.status_code == 409


def test_reviewer_can_reject(
    client,
    approval_setup,
):
    approval_id = approval_setup["approval_id"]

    response = client.post(
        f"/approvals/{approval_id}/reject",
        headers=approval_setup["headers"],
    )

    assert response.status_code == 200
    assert response.json()["status"] == "rejected"
    assert response.json()["executed_at"] is None


def test_requester_cannot_approve_own_request(
    client,
    approval_setup,
):
    db = approval_setup["db"]
    approval_id = approval_setup["approval_id"]

    approval = db.get(ApprovalRequest, approval_id)
    approval.requested_by_user_id = (
        approval_setup["reviewer_id"]
    )
    db.commit()

    response = client.post(
        f"/approvals/{approval_id}/approve",
        headers=approval_setup["headers"],
    )

    assert response.status_code == 403

    db.refresh(approval)
    assert approval.status == "pending"


def test_user_without_reviewer_permission_is_denied(
    client,
    approval_setup,
):
    db = approval_setup["db"]

    db.query(ApprovalReviewer).filter(
        ApprovalReviewer.tenant_id
        == approval_setup["tenant_id"]
    ).delete()
    db.commit()

    response = client.post(
        f"/approvals/{approval_setup['approval_id']}/approve",
        headers=approval_setup["headers"],
    )

    assert response.status_code == 403


def test_approval_requires_authentication(
    client,
    approval_setup,
):
    response = client.get("/approvals")
    assert response.status_code == 401




def test_pending_refund_cannot_execute(
    client,
    approval_setup,
):
    approval_id = approval_setup["approval_id"]

    response = client.post(
        f"/approvals/{approval_id}/execute",
        headers=approval_setup["headers"],
    )

    assert response.status_code == 409

    db = approval_setup["db"]
    assert db.query(SimulatedRefund).count() == 0


def test_approved_refund_executes_only_once(
    client,
    approval_setup,
):
    approval_id = approval_setup["approval_id"]
    headers = approval_setup["headers"]

    approved = client.post(
        f"/approvals/{approval_id}/approve",
        headers=headers,
    )
    assert approved.status_code == 200

    first = client.post(
        f"/approvals/{approval_id}/execute",
        headers=headers,
    )

    assert first.status_code == 200

    first_receipt = first.json()

    assert first_receipt["approval_request_id"] == (
        approval_id
    )
    assert first_receipt["simulation_reference"].startswith(
        "sim_"
    )

    # Execute the same request again.
    second = client.post(
        f"/approvals/{approval_id}/execute",
        headers=headers,
    )

    assert second.status_code == 200

    second_receipt = second.json()

    # The original receipt must be returned.
    assert second_receipt["id"] == first_receipt["id"]
    assert (
        second_receipt["simulation_reference"]
        == first_receipt["simulation_reference"]
    )

    db = approval_setup["db"]

    receipts = db.query(SimulatedRefund).filter(
        SimulatedRefund.approval_request_id == approval_id
    ).all()

    assert len(receipts) == 1

    approval = db.get(ApprovalRequest, approval_id)
    db.refresh(approval)

    assert approval.status == "executed"
    assert approval.executed_at is not None


def test_rejected_refund_cannot_execute(
    client,
    approval_setup,
):
    approval_id = approval_setup["approval_id"]
    headers = approval_setup["headers"]

    rejected = client.post(
        f"/approvals/{approval_id}/reject",
        headers=headers,
    )
    assert rejected.status_code == 200

    response = client.post(
        f"/approvals/{approval_id}/execute",
        headers=headers,
    )

    assert response.status_code == 409

    db = approval_setup["db"]
    assert db.query(SimulatedRefund).count() == 0


def test_non_reviewer_cannot_execute_refund(
    client,
    approval_setup,
):
    db = approval_setup["db"]

    db.query(ApprovalReviewer).filter(
        ApprovalReviewer.tenant_id
        == approval_setup["tenant_id"]
    ).delete()

    db.commit()

    response = client.post(
        f"/approvals/{approval_setup['approval_id']}/execute",
        headers=approval_setup["headers"],
    )

    assert response.status_code == 403
    assert db.query(SimulatedRefund).count() == 0
    
    
def test_cross_tenant_reviewer_cannot_access_approval(
    client,
    approval_setup,
):
    # Existing approval belongs to Tenant A.
    approval_id = approval_setup["approval_id"]
    db = approval_setup["db"]

    # Create a legitimate user in Tenant B.
    other_headers = user(
        client,
        "approval-other-tenant",
    )

    other_ticket_id = ticket(
        client,
        other_headers,
    )

    tenant_b = db.get(
        Ticket,
        other_ticket_id,
    ).tenant_id

    reviewer_b = (
        db.query(User)
        .filter(User.tenant_id == tenant_b)
        .one()
    )

    # Give Tenant B's user reviewer permissions
    # ONLY within Tenant B.
    db.add(
        ApprovalReviewer(
            tenant_id=tenant_b,
            user_id=reviewer_b.id,
        )
    )
    db.commit()

    # Tenant B must not see Tenant A's approval.
    response = client.get(
        "/approvals",
        headers=other_headers,
    )

    assert response.status_code == 200
    assert response.json() == []

    # Tenant B cannot approve, reject,
    # or execute Tenant A's request.
    for action in ["approve", "reject", "execute"]:
        response = client.post(
            f"/approvals/{approval_id}/{action}",
            headers=other_headers,
        )

        assert response.status_code == 404

    approval = db.get(
        ApprovalRequest,
        approval_id,
    )

    db.refresh(approval)

    assert approval.status == "pending"

    assert (
        db.query(SimulatedRefund)
        .filter(
            SimulatedRefund.approval_request_id
            == approval_id
        )
        .count()
        == 0
    )


def test_requester_cannot_execute_own_refund(
    client,
    approval_setup,
):
    db = approval_setup["db"]
    approval_id = approval_setup["approval_id"]
    reviewer_id = approval_setup["reviewer_id"]

    approval = db.get(
        ApprovalRequest,
        approval_id,
    )

    # Simulate a request that was approved
    # by someone other than the requester.
    approval.requested_by_user_id = reviewer_id
    approval.status = "approved"
    approval.decided_by_user_id = "other-reviewer"
    approval.decided_at = datetime.now(timezone.utc)

    db.commit()

    # The requester also has reviewer permissions,
    # but must not execute their own request.
    response = client.post(
        f"/approvals/{approval_id}/execute",
        headers=approval_setup["headers"],
    )

    assert response.status_code == 403

    db.refresh(approval)
    assert approval.status == "approved"
    assert approval.executed_at is None
    assert db.query(SimulatedRefund).count() == 0



def test_incomplete_approval_cannot_execute(
    client,
    approval_setup,
):
    db = approval_setup["db"]
    approval_id = approval_setup["approval_id"]

    approval = db.get(
        ApprovalRequest,
        approval_id,
    )

    # Deliberately create an inconsistent state.
    approval.status = "approved"
    approval.decided_by_user_id = "another-reviewer"
    approval.decided_at = None

    db.commit()

    response = client.post(
        f"/approvals/{approval_id}/execute",
        headers=approval_setup["headers"],
    )

    assert response.status_code == 409

    db.refresh(approval)

    assert approval.status == "approved"
    assert approval.executed_at is None
    assert db.query(SimulatedRefund).count() == 0
