from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.api.dependencies import TenantContext
from app.models.chunk import KBChunk
from sqlalchemy import func, literal_column, select


class TenantRepository:
    """Only exposes tenant-scoped operations for tenant-owned data."""
    def __init__(self, db: Session, context: TenantContext):
        self.db, self.context = db, context

    def get(self, model, object_id: str):
        return self.db.scalar(select(model).where(model.id == object_id, model.tenant_id == self.context.tenant_id))

    def get_all(self, model):
        return list(self.db.scalars(select(model).where(model.tenant_id == self.context.tenant_id)))

    def delete(self, model, object_id: str):
        obj = self.get(model, object_id)
        if obj:
            self.db.delete(obj)
        return obj
    
    
    def search_chunks(self , query:str , limit:int=5 ) ->list[dict]:
        
        english = literal_column("'english'::regconfig")
        search_vector = func.to_tsvector(english, KBChunk.content)
        search_query = func.plainto_tsquery(english, query)
        score = func.ts_rank(search_vector, search_query)
        
        statement = (
            select(KBChunk,score)
            .where(
                KBChunk.tenant_id == self.context.tenant_id,
                search_vector.bool_op("@@")(search_query)
            )
            .order_by(score.desc(),KBChunk.id)
            .limit(limit)
        )
        
        rows = self.db.execute(statement).all()
        
        return [
            {
                "id": chunk.id,
                "document_id": chunk.document_id,
                "content": chunk.content,
                "score": float(rank),
            }
            for chunk, rank in rows
        ]