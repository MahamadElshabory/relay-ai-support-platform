"""add simulated refund executions

Revision ID: 34771fb8f200
Revises: c57fdc5e0ded
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '34771fb8f200'
down_revision: Union[str, None] = 'c57fdc5e0ded'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    op.create_table(
        "simulated_refunds",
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
            "approval_request_id",
            sa.String(36),
            sa.ForeignKey("approval_requests.id"),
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
            "simulation_reference",
            sa.String(80),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint(
            "approval_request_id",
            name="uq_simulated_refund_approval",
        ),
    )


def downgrade() -> None:
    op.drop_table("simulated_refunds")

