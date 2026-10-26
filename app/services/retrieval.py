from typing import Protocol
from app.services.embeddings import OllamaEmbeddings
from app.services.vectors import QdrantVectors


class Retriever(Protocol):
    def search(self, tenant_id: str, query: str, limit: int) -> list[dict]: ...


class DenseRetriever:
    def __init__(self, embedder: OllamaEmbeddings, vectors: QdrantVectors):
        self.embedder, self.vectors = embedder, vectors

    def search(self, tenant_id: str, query: str, limit: int) -> list[dict]:
        vector = self.embedder.embed([query])[0]
        return self.vectors.search(tenant_id, vector, limit)
