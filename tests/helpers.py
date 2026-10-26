def ticket(client, headers):
    response = client.post('/tickets', json={'subject': 'Refund', 'message': 'Where is order 123?'}, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()['id']


def document(client, headers):
    response = client.post('/documents', files={'file': ('policy.md', b'# Policy\nRefund after 30 days not allowed', 'text/markdown')}, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()['id']

