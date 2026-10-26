from datetime import datetime
from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from app.db.session import Base
from app.models.common import uid, now


class KBChunk(Base):
    __tablename__ = 'kb_chunks'
    __table_args__ = (Index('ix_chunks_tenant_document', 'tenant_id', 'document_id'),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    tenant_id: Mapped[str] = mapped_column(ForeignKey('tenants.id'), nullable=False)
    document_id: Mapped[str] = mapped_column(ForeignKey('kb_documents.id'), nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)

