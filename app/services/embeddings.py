import httpx
from app.core.config import get_settings


class EmbeddingError(Exception):
    pass


class OllamaEmbeddings:
    def embed(self, texts: list[str]) -> list[list[float]]:
        settings = get_settings()
        try:
            response = httpx.post(
                f'{settings.ollama_url}/api/embed',
                json={'model': settings.embedding_model, 'input': texts}, timeout=60,
            )
            response.raise_for_status()
            vectors = response.json()['embeddings']
            if len(vectors) != len(texts) or not vectors or not vectors[0]:
                raise ValueError('Invalid embedding dimensions')
            return vectors
        except (httpx.HTTPError, KeyError, ValueError, TypeError) as e:
            raise EmbeddingError('Embedding service unavailable or returned invalid data') from e


def get_embedder():
    return OllamaEmbeddings()
