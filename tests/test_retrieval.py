from tests.conftest import user
from tests.helpers import ticket, document

def test_dense_search_never_leaks_across_tenants(client):
    a = user(client, 'a'); b = user(client, 'b')
    document(client, a); document(client, b)  # identical source text
    a_results = client.post('/knowledge/search', json={'query': 'refund policy'}, headers=a).json()['results']
    b_results = client.post('/knowledge/search', json={'query': 'refund policy'}, headers=b).json()['results']
    assert len(a_results) == len(b_results) == 1
    assert a_results[0]['chunk_id'] != b_results[0]['chunk_id']

