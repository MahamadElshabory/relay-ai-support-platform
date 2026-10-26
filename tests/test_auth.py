from tests.conftest import user
from tests.helpers import ticket, document

def test_health(client):
    assert client.get('/health').json() == {'status': 'ok'}


def test_register_login_and_me(client):
    a = user(client, 'a')
    assert client.get('/auth/me', headers=a).status_code == 200


def test_duplicate_email(client):
    user(client, 'a')
    r = client.post('/auth/register', json={'tenant_name': 'Duplicate', 'email': 'a@example.com', 'password': 'SafePassword12!'})
    assert r.status_code == 409


def test_invalid_login(client):
    user(client, 'a')
    assert client.post('/auth/login', json={'email': 'a@example.com', 'password': 'wrong'}).status_code == 401


def test_missing_auth(client):
    assert client.get('/tickets').status_code == 401


def test_invalid_token(client):
    assert client.get('/tickets', headers={'Authorization': 'Bearer invalid'}).status_code == 401

