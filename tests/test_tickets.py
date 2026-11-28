from tests.conftest import user
from tests.helpers import ticket


def test_create_read_own_ticket(client):
    a = user(client, "a")
    id_ = ticket(client, a)

    assert client.get(f"/tickets/{id_}", headers=a).status_code == 200


def test_list_ticket_isolation(client):
    a = user(client, "a")
    b = user(client, "b")
    ticket(client, b)

    assert client.get("/tickets", headers=a).json() == []


def test_cross_tenant_ticket_read(client):
    a = user(client, "a")
    b = user(client, "b")
    id_ = ticket(client, b)

    assert client.get(f"/tickets/{id_}", headers=a).status_code == 404


def test_cross_tenant_ticket_update(client):
    a = user(client, "a")
    b = user(client, "b")
    id_ = ticket(client, b)

    assert (
        client.patch(
            f"/tickets/{id_}",
            json={"status": "closed"},
            headers=a,
        ).status_code
        == 404
    )
    assert client.get(f"/tickets/{id_}", headers=b).json()["status"] == "open"


def test_cross_tenant_ticket_delete(client):
    a = user(client, "a")
    b = user(client, "b")
    id_ = ticket(client, b)

    assert client.delete(f"/tickets/{id_}", headers=a).status_code == 404
    assert client.get(f"/tickets/{id_}", headers=b).status_code == 200


def test_own_ticket_update_delete(client):
    a = user(client, "a")
    id_ = ticket(client, a)

    assert (
        client.patch(
            f"/tickets/{id_}",
            json={"status": "closed"},
            headers=a,
        ).json()["status"]
        == "closed"
    )
    assert client.delete(f"/tickets/{id_}", headers=a).status_code == 204