"""add refund approval requests

Revision ID: bddc6c435b31
Revises: bf4eae305f72
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'bddc6c435b31'
down_revision: Union[str, None] = 'bf4eae305f72'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    op.create_table(
        "approval_requests",
        sa.Column(
            "id",
            sa.String(36),
            primary_key=True,
        ),
        sa.Column(
            "tenant_id",
            sa.String(36),
            sa.ForeignKey("tenants.id"),
            nullable=False,
        ),
        sa.Column(
            "order_id",
            sa.String(36),
            sa.ForeignKey("orders.id"),
            nullable=False,
        ),
        sa.Column(
            "requested_by_user_id",
            sa.String(36),
            nullable=False,
        ),
        sa.Column(
            "amount",
            sa.Numeric(12, 2),
            nullable=False,
        ),
        sa.Column(
            "currency",
            sa.String(3),
            nullable=False,
        ),
        sa.Column(
            "reason",
            sa.Text(),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.String(20),
            nullable=False,
            server_default="pending",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "decided_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "decided_by_user_id",
            sa.String(36),
            nullable=True,
        ),
        sa.Column(
            "executed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )

    op.create_index(
        "ix_approval_requests_tenant_id",
        "approval_requests",
        ["tenant_id"],
    )

    op.create_index(
        "ix_approval_requests_order_id",
        "approval_requests",
        ["order_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_approval_requests_order_id")
    op.drop_index("ix_approval_requests_tenant_id")
    op.drop_table("approval_requests")