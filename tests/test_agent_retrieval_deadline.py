
from time import monotonic

import httpx

from app.services.agent.deadline import (
    set_deadline,
    reset_deadline,
)
from app.services.embeddings import OllamaEmbeddings


def test_embedding_request_respects_deadline(monkeypatch):
    captured = {}

    def fake_post(url, json, timeout):
        captured["timeout"] = timeout

        return httpx.Response(
            200,
            json={"embeddings": [[0.1, 0.2]]},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(
        "app.services.embeddings.httpx.post",
        fake_post,
    )

    token = set_deadline(monotonic() + 3.0)

    try:
        result = OllamaEmbeddings().embed(["Hello"])
    finally:
        reset_deadline(token)

    assert result == [[0.1, 0.2]]
    assert 0 < captured["timeout"].read <= 3.0
