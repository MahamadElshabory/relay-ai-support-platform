"""Small Qdrant HTTP adapter; avoids coupling the app to a specific client SDK."""
import httpx
from app.core.config import get_settings
from app.services.agent.deadline import bounded_httpx_timeout
from app.services.agent.deadline import bounded_httpx_timeout


class QdrantVectors:
    def __init__(self):
        settings = get_settings()
        self.url = settings.qdrant_url.rstrip('/')
        self.collection = settings.qdrant_collection

    def ensure(self, dimensions: int):
        with httpx.Client(
            timeout=bounded_httpx_timeout(
                httpx.Timeout(15.0)
            )
        ) as client:
            response = client.get(f'{self.url}/collections/{self.collection}')
            if response.status_code == 404:
                created = client.put(
                    f'{self.url}/collections/{self.collection}',
                    json={'vectors': {'size': dimensions, 'distance': 'Cosine'}},
                )
                created.raise_for_status()
                indexed = client.put(
                    f'{self.url}/collections/{self.collection}/index',
                    json={'field_name': 'tenant_id', 'field_schema': 'keyword'},
                )
                indexed.raise_for_status()
            else:
                response.raise_for_status()

    def upsert(self, points: list[dict], dimensions: int):
        self.ensure(dimensions)
        with httpx.Client(
            timeout=bounded_httpx_timeout(
                httpx.Timeout(30.0)
            )
        ) as client:
            response = client.put(
                f'{self.url}/collections/{self.collection}/points?wait=true',
                json={'points': points},
            )
            response.raise_for_status()

    def search(self, tenant_id: str, vector: list[float], limit: int):
        with httpx.Client(
            timeout=bounded_httpx_timeout(
                httpx.Timeout(30.0)
            )
        ) as client:
            response = client.post(
                f'{self.url}/collections/{self.collection}/points/query',
                json={
                    'query': vector,
                    'filter': {'must': [{'key': 'tenant_id', 'match': {'value': tenant_id}}]},
                    'limit': limit,
                    'with_payload': True,
                },
            )
            response.raise_for_status()
            points = response.json()['result']['points']
        return [
            {'chunk_id': str(p['id']), 'document_id': p['payload']['document_id'],
             'content': p['payload']['content'], 'score': p['score']}
            for p in points
        ]

    def delete_document(self, tenant_id: str, document_id: str):
        with httpx.Client(
            timeout=bounded_httpx_timeout(
                httpx.Timeout(15.0)
            )
        ) as client:
            exists = client.get(f'{self.url}/collections/{self.collection}')
            if exists.status_code == 404:
                return
            exists.raise_for_status()
            response = client.post(
                f'{self.url}/collections/{self.collection}/points/delete?wait=true',
                json={'filter': {'must': [
                    {'key': 'tenant_id', 'match': {'value': tenant_id}},
                    {'key': 'document_id', 'match': {'value': document_id}},
                ]}},
            )
            response.raise_for_status()


def get_vector_store():
    return QdrantVectors()
