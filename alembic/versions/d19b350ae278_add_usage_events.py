
"""add usage events

Revision ID: d19b350ae278
Revises: 0002_sparse_search
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d19b350ae278"
down_revision: Union[str, None] = "0002_sparse_search"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:

    op.create_table(
        "usage_events",

        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("tenant_id", sa.String(36), nullable=False),
        sa.Column("model", sa.String(100), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),

        sa.Column("input_tokens", sa.Integer(), nullable=True),
        sa.Column("output_tokens", sa.Integer(), nullable=True),

        sa.Column("latency_ms", sa.Integer(), nullable=False),

        sa.Column(
            "estimated_cost_usd",
            sa.Numeric(precision=16, scale=8),
            nullable=True,
        ),

        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),

        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
        ),

        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        "ix_usage_events_tenant_id",
        "usage_events",
        ["tenant_id"],
        unique=False,
    )


def downgrade() -> None:

    op.drop_index(
        "ix_usage_events_tenant_id",
        table_name="usage_events",
    )

    op.drop_table("usage_events")
