"""add prompt version to usage events

Revision ID: 6ee276cb3c12
Revises: d19b350ae278
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '6ee276cb3c12'
down_revision: Union[str, None] = 'd19b350ae278'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "usage_events",
        sa.Column(
            "prompt_version",
            sa.String(length=32),
            nullable=True,
        ),
    )


def downgrade() -> None:
    op.drop_column(
        "usage_events",
        "prompt_version",
    )
