"""add mock orders table

Revision ID: 7336742b556d
Revises: 836e78a53790
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '7336742b556d'
down_revision: Union[str, None] = '836e78a53790'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    op.create_table(
        "orders",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "tenant_id",
            sa.String(36),
            sa.ForeignKey("tenants.id"),
            nullable=False,
        ),
        sa.Column(
            "order_number",
            sa.String(50),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.String(30),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "tenant_id",
            "order_number",
            name="uq_orders_tenant_number",
        ),
    )


def downgrade() -> None:
    op.drop_table("orders")

