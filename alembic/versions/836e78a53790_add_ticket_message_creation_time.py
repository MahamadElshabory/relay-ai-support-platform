"""add ticket message creation time

Revision ID: 836e78a53790
Revises: 6ee276cb3c12
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '836e78a53790'
down_revision: Union[str, None] = '6ee276cb3c12'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "ticket_messages",
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column(
        "ticket_messages",
        "created_at",
    )
