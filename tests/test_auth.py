from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from api.auth import require_api_token
from api.main import MAX_TURNS, app, ensure_turns_left

TOKEN = "test-token"
PROTECTED = [("POST", "/chat"), ("POST", "/approvals/any-id"),
             ("GET", "/handoffs")]


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("API_TOKEN", TOKEN)
    monkeypatch.setenv("OPENAI_API_KEY", "test")
    app.dependency_overrides.pop(
        require_api_token, None)
    return TestClient(app)


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_health_is_public(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.parametrize("method, path", PROTECTED)
def test_missing_token_is_rejected(client, method, path):
    assert client.request(method, path, json={}).status_code == 401


@pytest.mark.parametrize("method, path", PROTECTED)
def test_wrong_token_is_rejected(client, method, path):
    response = client.request(method, path, json={}, headers=bearer("wrong"))
    assert response.status_code == 401


@pytest.mark.parametrize("token", [None, "wrong"])
def test_401_asks_for_a_bearer_token(client, token):
    headers = bearer(token) if token else {}
    response = client.get("/handoffs", headers=headers)
    assert response.json() == {"detail": "Unauthorized"}
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_valid_token_is_accepted(client):
    assert client.get("/handoffs", headers=bearer(TOKEN)).status_code == 200


def test_empty_token_fails_closed(client, monkeypatch):
    monkeypatch.setenv("API_TOKEN", "")  # empty counts as missing
    assert client.get("/handoffs", headers=bearer(TOKEN)).status_code == 503


def test_turn_limit_allows_last_turn():
    ensure_turns_left(SimpleNamespace(turns=MAX_TURNS - 1))


def test_turn_limit_blocks_after_max():
    with pytest.raises(HTTPException) as exc:
        ensure_turns_left(SimpleNamespace(turns=MAX_TURNS))
    assert exc.value.status_code == 429
