from typing import Protocol
from app.api.dependencies import TenantContext
from app.db import session
from app.repositories.tenant import TenantRepository
from app.services.embeddings import OllamaEmbeddings
from app.services.vectors import QdrantVectors
from app.services.agent.db_timeout import apply_agent_statement_timeout


class Retriever(Protocol):
    def search(self, tenant_id: str, query: str, limit: int) -> list[dict]: ...


class DenseRetriever:
    def __init__(self, embedder: OllamaEmbeddings, vectors: QdrantVectors):
        self.embedder, self.vectors = embedder, vectors

    def search(self, tenant_id: str, query: str, limit: int) -> list[dict]:
        vector = self.embedder.embed([query])[0]
        return self.vectors.search(tenant_id, vector, limit)


class SparseRetriever:

    def __init__(
        self,
        db: session,
        context: TenantContext,
    ):
        self.db = db
        self.repository = TenantRepository(
            db,
            context,
        )

    def search(
        self,
        tenant_id: str,
        query: str,
        limit: int,
    ) -> list[dict]:

        if tenant_id != self.repository.context.tenant_id:
            raise ValueError("Tenant context mismatch")

        # Apply the remaining agent time budget
        # before querying PostgreSQL.
        apply_agent_statement_timeout(self.db)

        return self.repository.search_chunks(
            query,
            limit,
        )



class HybridRetriever :
    
    CANDIDATE_LIMIT = 20
    RRF_K = 60
    
    def __init__(self, dense: DenseRetriever, sparse: SparseRetriever):
        self.dense = dense
        self.sparse = sparse
    
    def search(self, tenant_id:str , query:str , limit:int) ->list[dict]:
        cnadidate_limit = max(self.CANDIDATE_LIMIT , limit)
        dense_hits = self.dense.search(tenant_id , query , cnadidate_limit)
        sparse_hits = self.sparse.search(tenant_id , query , cnadidate_limit)
        
        fused = {}
        for hits , id_keys in ((dense_hits , "chunk_id") , (sparse_hits , "id")):
            for ranks , hit in enumerate(hits , start=1):
                chunk_id = hit[id_keys]
                
                if chunk_id not in fused:
                    fused[chunk_id] = {
                        "chunk_id" : chunk_id,
                        "document_id" : hit["document_id"],
                        "content" : hit["content"],
                        "score" : 0.0
                    }
                    
                fused[chunk_id]["score"] += 1 / (self.RRF_K + ranks)
                
        ranked = sorted(
            fused.values(),
            key = lambda hit: (-hit["score"], hit["chunk_id"]),
        )
        return ranked[:limit]
        