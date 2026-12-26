
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from decimal import Decimal
from threading import Barrier
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, inspect
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.api.dependencies import TenantContext
from app.db.session import get_db
from app.models import User
from app.models.ticket import Ticket
from app.models.order import Order
from app.models.approval_request import ApprovalRequest
from app.models.approval_reviewer import ApprovalReviewer
from app.models.simulated_refund import SimulatedRefund
from app.services.agent.refund_execution import (
    execute_simulated_refund,
)

from tests.conftest import user
from tests.helpers import ticket


def test_concurrent_refund_execution_creates_one_receipt(client):
    database_url = os.environ.get("RELAY_TEST_DATABASE_URL")

    if not database_url:
        pytest.skip(
            "Set RELAY_TEST_DATABASE_URL to an isolated "
            "PostgreSQL test database"
        )

    url = make_url(database_url)

    if (
        url.get_backend_name() != "postgresql"
        or "test" not in (url.database or "").lower()
    ):
        pytest.fail(
            "Refusing to run against a non-test database"
        )

    engine = create_engine(
        database_url,
        pool_size=5,
        connect_args={"connect_timeout": 5},
    )

    # Temporarily connect the test API client
    # to the dedicated PostgreSQL database.
    original_override = (
        client.app.dependency_overrides.get(get_db)
    )

    def postgres_db():
        with Session(engine) as db:
            yield db

    try:
        required_tables = {
            "users",
            "tenants",
            "orders",
            "tickets",
            "approval_requests",
            "approval_reviewers",
            "simulated_refunds",
        }

        actual_tables = set(
            inspect(engine).get_table_names()
        )

        assert required_tables <= actual_tables, (
            "Run Alembic migrations on relay_test first"
        )

        client.app.dependency_overrides[get_db] = postgres_db

        # Register a real tenant/user in the
        # isolated PostgreSQL test database.
        headers = user(
            client,
            f"pg-concurrency-{uuid4().hex[:8]}",
        )

        ticket_id = ticket(client, headers)

        with Session(engine) as db:
            tenant_id = db.get(Ticket, ticket_id).tenant_id

            reviewer = (
                db.query(User)
                .filter(User.tenant_id == tenant_id)
                .one()
            )

            reviewer_id = reviewer.id

            order = Order(
                tenant_id=tenant_id,
                order_number=f"CON-{uuid4().hex[:8]}",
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
                reason="Concurrency verification",
                status="approved",
                decided_by_user_id=reviewer_id,
                decided_at=datetime.now(timezone.utc),
            )

            grant = ApprovalReviewer(
                tenant_id=tenant_id,
                user_id=reviewer_id,
            )

            db.add_all([approval, grant])
            db.commit()

            approval_id = approval.id

        ctx = TenantContext(
            tenant_id=tenant_id,
            user_id=reviewer_id,
        )

        # Synchronize the start of both threads.
        barrier = Barrier(2)

        def execute_once():
            # Each thread gets its own DB session.
            with Session(engine) as db:
                barrier.wait(timeout=10)

                receipt = execute_simulated_refund(
                    db=db,
                    ctx=ctx,
                    approval_id=approval_id,
                )

                return (
                    receipt.id,
                    receipt.simulation_reference,
                )

        with ThreadPoolExecutor(max_workers=2) as pool:
            future_a = pool.submit(execute_once)
            future_b = pool.submit(execute_once)

            result_a = future_a.result(timeout=30)
            result_b = future_b.result(timeout=30)

        # Both requests must resolve to the
        # SAME simulated refund.
        assert result_a == result_b

        with Session(engine) as db:
            receipts = (
                db.query(SimulatedRefund)
                .filter(
                    SimulatedRefund.approval_request_id
                    == approval_id
                )
                .all()
            )

            assert len(receipts) == 1

            approval = db.get(
                ApprovalRequest,
                approval_id,
            )

            assert approval.status == "executed"
            assert approval.executed_at is not None

    finally:
        if original_override is None:
            client.app.dependency_overrides.pop(
                get_db, None
            )
        else:
            client.app.dependency_overrides[
                get_db
            ] = original_override

        engine.dispose()
