from datetime import datetime
from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint 
from sqlalchemy.orm import Mapped, mapped_column
from app.db.session import Base
from sqlalchemy import text
from app.models.common import uid, now


class TicketMessage(Base):
    __tablename__ = 'ticket_messages'
    __table_args__ = (Index('ix_messages_tenant_ticket', 'tenant_id', 'ticket_id'),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    tenant_id: Mapped[str] = mapped_column(ForeignKey('tenants.id'), nullable=False)
    ticket_id: Mapped[str] = mapped_column(ForeignKey('tickets.id'), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    is_customer: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
    )

