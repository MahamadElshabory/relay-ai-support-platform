from sqlalchemy import select
from sqlalchemy.orm import Session
from app.api.dependencies import TenantContext


class TenantRepository:
    """Only exposes tenant-scoped operations for tenant-owned data."""
    def __init__(self, db: Session, context: TenantContext):
        self.db, self.context = db, context

    def get(self, model, object_id: str):
        return self.db.scalar(select(model).where(model.id == object_id, model.tenant_id == self.context.tenant_id))

    def list(self, model):
        return list(self.db.scalars(select(model).where(model.tenant_id == self.context.tenant_id)))

    def delete(self, model, object_id: str):
        obj = self.get(model, object_id)
        if obj:
            self.db.delete(obj)
        return obj
