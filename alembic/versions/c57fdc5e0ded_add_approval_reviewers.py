"""add approval reviewers

Revision ID: c57fdc5e0ded
Revises: bddc6c435b31
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'c57fdc5e0ded'
down_revision: Union[str, None] = 'bddc6c435b31'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    op.create_table(
        "approval_reviewers",
        sa.Column(
            "tenant_id",
            sa.String(36),
            sa.ForeignKey("tenants.id"),
            primary_key=True,
        ),
        sa.Column(
            "user_id",
            sa.String(36),
            sa.ForeignKey("users.id"),
            primary_key=True,
        ),
    )


def downgrade() -> None:
    op.drop_table("approval_reviewers")

