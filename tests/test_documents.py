from tests.conftest import user
from tests.helpers import ticket, document


def test_upload_and_read_document(client):
    a = user(client, "a")
    id_ = document(client, a)
    assert client.get(f"/documents/{id_}", headers=a).json()["status"] == "ready"


def test_cross_tenant_document_read(client):
    a = user(client, "a")
    b = user(client, "b")
    id_ = document(client, b)
    assert client.get(f"/documents/{id_}", headers=a).status_code == 404


def test_cross_tenant_document_update(client):
    a = user(client, "a")
    b = user(client, "b")
    id_ = document(client, b)

    assert (
        client.patch(
            f"/documents/{id_}",
            json={"title": "Stolen"},
            headers=a,
        ).status_code
        == 404
    )
    assert client.get(f"/documents/{id_}", headers=b).json()["title"] != "Stolen"


def test_cross_tenant_document_delete(client):
    a = user(client, "a")
    b = user(client, "b")
    id_ = document(client, b)

    assert client.delete(f"/documents/{id_}", headers=a).status_code == 404
    assert client.get(f"/documents/{id_}", headers=b).status_code == 200


def test_document_list_isolation(client):
    a = user(client, "a")
    b = user(client, "b")
    document(client, b)

    assert client.get("/documents", headers=a).json() == []


def test_own_document_update_delete(client):
    a = user(client, "a")
    id_ = document(client, a)

    assert (
        client.patch(
            f"/documents/{id_}",
            json={"title": "Refund Policy"},
            headers=a,
        ).status_code
        == 200
    )
    assert client.delete(f"/documents/{id_}", headers=a).status_code == 204


def test_reject_bad_extension(client):
    a = user(client, "a")
    assert (
        client.post(
            "/documents",
            files={"file": ("script.exe", b"payload")},
            headers=a,
        ).status_code
        == 422
    )


def test_empty_document_is_controlled_failure(client):
    a = user(client, "a")
    assert (
        client.post(
            "/documents",
            files={"file": ("empty.md", b"")},
            headers=a,
        ).status_code
        == 422
    )
    assert client.get("/documents", headers=a).json()[0]["status"] == "failed"


def test_upload_rejects_client_tenant_override(client):
    a = user(client, "a")
    b = user(client, "b")

    tenant_b = client.get("/auth/me", headers=b).json()["tenant_id"]

    r = client.post(
        "/documents",
        data={"tenant_id": tenant_b},
        files={"file": ("doc.md", b"Owner data")},
        headers=a,
    )

    assert r.status_code == 201
    assert client.get("/documents", headers=b).json() == []


def test_corrupt_pdf_controlled_failure(client):
    a = user(client, "a")
    r = client.post(
        "/documents",
        files={"file": ("broken.pdf", b"not a PDF")},
        headers=a,
    )

    assert r.status_code == 422
    assert client.get("/documents", headers=a).json()[0]["status"] == "failed"