"""add agent audit tables

Revision ID: bf4eae305f72
Revises: 7336742b556d
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'bf4eae305f72'
down_revision: Union[str, None] = '7336742b556d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "agent_runs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "tenant_id",
            sa.String(36),
            sa.ForeignKey("tenants.id"),
            nullable=False,
        ),
        sa.Column("user_id", sa.String(36), nullable=False),
        sa.Column("request_text", sa.Text(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("final_answer", sa.Text(), nullable=True),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "finished_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )

    op.create_index(
        "ix_agent_runs_tenant_id",
        "agent_runs",
        ["tenant_id"],
    )

    op.create_table(
        "agent_steps",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "run_id",
            sa.String(36),
            sa.ForeignKey("agent_runs.id"),
            nullable=False,
        ),
        sa.Column(
            "tenant_id",
            sa.String(36),
            sa.ForeignKey("tenants.id"),
            nullable=False,
        ),
        sa.Column("step_number", sa.Integer(), nullable=False),
        sa.Column("event_type", sa.String(30), nullable=False),
        sa.Column("tool_name", sa.String(100), nullable=True),
        sa.Column("details", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "run_id",
            "step_number",
            name="uq_agent_steps_run_number",
        ),
    )

    op.create_index(
        "ix_agent_steps_run_id",
        "agent_steps",
        ["run_id"],
    )

    op.create_index(
        "ix_agent_steps_tenant_id",
        "agent_steps",
        ["tenant_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_agent_steps_tenant_id")
    op.drop_index("ix_agent_steps_run_id")
    op.drop_table("agent_steps")

    op.drop_index("ix_agent_runs_tenant_id")
    op.drop_table("agent_runs")
