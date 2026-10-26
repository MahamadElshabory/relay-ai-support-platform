import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.db.session import Base, get_db
from app.main import app
from app.services.embeddings import get_embedder
from app.services.vectors import get_vector_store


class FakeEmbedder:
    def embed(self, texts):
        # deterministic vectors for tests (not real semantic embeddings)
        return [[1.0, float(len(t) % 19 + 1)] for t in texts]


class FakeVectors:
    def __init__(self):
        self.points = {}

    def upsert(self, points, dimensions):
        for point in points:
            self.points[point['id']] = point

    def search(self, tenant_id, vector, limit):
        return [{'chunk_id': p['id'], 'document_id': p['payload']['document_id'],
                 'content': p['payload']['content'], 'score': 1.0}
                for p in self.points.values() if p['payload']['tenant_id'] == tenant_id][:limit]

    def delete_document(self, tenant_id, document_id):
        self.points = {key: p for key, p in self.points.items() if not (
            p['payload']['tenant_id'] == tenant_id and p['payload']['document_id'] == document_id)}


@pytest.fixture
def client():
    engine = create_engine('sqlite://', connect_args={'check_same_thread': False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    local = sessionmaker(bind=engine, expire_on_commit=False)
    fake_vectors = FakeVectors()
    def db_override():
        with local() as db:
            yield db
    app.dependency_overrides[get_db] = db_override
    app.dependency_overrides[get_embedder] = lambda: FakeEmbedder()
    app.dependency_overrides[get_vector_store] = lambda: fake_vectors
    with TestClient(app) as result:
        yield result
    app.dependency_overrides.clear()
    engine.dispose()


def user(client, label):
    email = f'{label}@example.com'
    client.post('/auth/register', json={'tenant_name': label + ' corp', 'email': email, 'password': 'SafePassword12!'})
    token = client.post('/auth/login', json={'email': email, 'password': 'SafePassword12!'}).json()['access_token']
    return {'Authorization': f'Bearer {token}'}
