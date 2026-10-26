from tests.conftest import user
from tests.helpers import ticket, document

def test_expired_token_rejected(client):
    import jwt
    from datetime import datetime, timedelta, timezone
    from app.core.config import get_settings
    a = user(client, 'a')
    payload = client.get('/auth/me', headers=a).json()
    expired = jwt.encode({
        'sub': payload['user_id'], 'tenant_id': payload['tenant_id'],
        'exp': datetime.now(timezone.utc) - timedelta(minutes=1),
    }, get_settings().jwt_secret, algorithm='HS256')
    assert client.get('/auth/me', headers={'Authorization': f'Bearer {expired}'}).status_code == 401


def test_document_owner_search_and_delete(client):
    a = user(client, 'a')
    id_ = document(client, a)
    assert len(client.post('/knowledge/search', json={'query': 'refund'}, headers=a).json()['results']) == 1
    assert client.delete(f'/documents/{id_}', headers=a).status_code == 204
    assert client.post('/knowledge/search', json={'query': 'refund'}, headers=a).json()['results'] == []

